"""
Evidence-backed Persona Discovery & Faculty Approval Pipeline:
Extracts notable personalities, scientists, mathematicians, or mentors from indexed textbook chunks,
attaches verifiable evidence chunk IDs, stores pending proposals in persona_proposals,
and never auto-publishes without faculty/admin approval.
"""
from __future__ import annotations

import json
import re
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from backend.config import settings
from backend.core.security import record_audit_log
from backend.database.connection import get_db_connection
from backend.services.catalog import canonical_subject_id_for_api

_PROPER_NAME_RE = re.compile(
    r"\b([A-Z][a-z]{2,}(?:\s+(?:of|the|von|de|Raje|Maharaj|Rao|Bai|Bai|Sant|Shri))?(?:\s+[A-Z][a-z]{2,}){1,2})\b"
)
_IGNORE_TITLES = {
    "Maharashtra State Board",
    "United Nations",
    "Environmental Studies",
    "Science And Technology",
    "Pythagoras Theorem",
    "Treaty Of Purandar",
    "Coordinate Geometry",
    "Similar Triangles",
}


def discover_candidate_personas(subject_id: str, limit: int = 8) -> list[dict[str, Any]]:
    """Scan indexed textbook_chunks for curriculum-supported figures with exact chunk citations."""
    api_sub = canonical_subject_id_for_api(subject_id)
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT chunk_id, chapter_id, physical_page, content FROM textbook_chunks WHERE subject_id = ? LIMIT 400",
            (api_sub,),
        ).fetchall()

    freq: Counter[str] = Counter()
    evidence_map: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        matches = set(_PROPER_NAME_RE.findall(r["content"] or ""))
        for name in matches:
            if name in _IGNORE_TITLES or any(w in name for w in ("Chapter", "Figure", "Activity", "Exercise", "Question", "Table")):
                continue
            freq[name] += 1
            lst = evidence_map.setdefault(name, [])
            if len(lst) < 3:
                lst.append(
                    {
                        "chunk_id": r["chunk_id"],
                        "chapter_id": r["chapter_id"],
                        "physical_page": r["physical_page"],
                        "excerpt": (r["content"] or "")[:200],
                    }
                )

    candidates: list[dict[str, Any]] = []
    for name, cnt in freq.most_common(limit * 3):
        if cnt < 2:
            continue
        evs = evidence_map.get(name, [])
        chaps = sorted({e["chapter_id"] for e in evs if e.get("chapter_id")})
        candidates.append(
            {
                "candidate_name": name,
                "subject_id": api_sub,
                "mention_count": cnt,
                "suggested_chapters": chaps,
                "evidence": evs,
            }
        )
        if len(candidates) >= limit:
            break
    return candidates


def create_persona_proposal(
    actor_user_id: str,
    subject_id: str,
    candidate_name: str,
    evidence: list[dict[str, Any]],
) -> dict[str, Any]:
    api_sub = canonical_subject_id_for_api(subject_id)
    if not evidence:
        raise ValueError("Cannot propose a persona without verified supporting evidence excerpts.")
    with get_db_connection() as conn:
        for e in evidence:
            row = conn.execute("""SELECT tc.chapter_id,tc.content,tc.physical_page FROM textbook_chunks tc
                JOIN source_documents sd ON sd.source_id=tc.source_id WHERE tc.chunk_id=? AND tc.subject_id=?
                AND sd.approval_status='approved' AND sd.classroom_id IS NULL""",(e.get("chunk_id"),api_sub)).fetchone()
            if not row or e.get("chapter_id")!=row["chapter_id"]:
                raise ValueError("Evidence does not match the subject and chapter.")
            e.update(excerpt=row["content"][:200],physical_page=row["physical_page"])
    pid = f"prop_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO persona_proposals (proposal_id, proposed_by, subject_id, candidate_name, evidence_json, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?)
            """,
            (pid, actor_user_id, api_sub, candidate_name.strip(), json.dumps(evidence, ensure_ascii=False), now),
        )
        conn.commit()
    return {
        "proposal_id": pid,
        "subject_id": api_sub,
        "candidate_name": candidate_name.strip(),
        "evidence": evidence,
        "status": "pending",
        "created_at": now,
    }


def list_persona_proposals(subject_id: Optional[str] = None, status: Optional[str] = None) -> list[dict[str, Any]]:
    with get_db_connection() as conn:
        sql = "SELECT * FROM persona_proposals WHERE 1=1"
        params: list[Any] = []
        if subject_id:
            sql += " AND subject_id = ?"
            params.append(canonical_subject_id_for_api(subject_id))
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY created_at DESC"
        rows = conn.execute(sql, tuple(params)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["evidence"] = json.loads(d.pop("evidence_json", "[]"))
        out.append(d)
    return out


def review_persona_proposal(
    proposal_id: str,
    decision: str,
    reviewer_user_id: str,
    short_description: Optional[str] = None,
    relevant_chapter_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    if decision not in ("approved", "rejected"):
        raise ValueError("Decision must be 'approved' or 'rejected'.")
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM persona_proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
        if not row:
            raise ValueError("Proposal not found.")
        conn.execute(
            "UPDATE persona_proposals SET status = ?, reviewed_by = ?, reviewed_at = ? WHERE proposal_id = ?",
            (decision, reviewer_user_id, now, proposal_id),
        )
        created_persona_id = None
        if decision == "approved":
            slug = re.sub(r"[^a-z0-9]+", "_", row["candidate_name"].lower()).strip("_")[:36]
            created_persona_id = slug
            sub_id = row["subject_id"]
            ev = json.loads(row["evidence_json"] or "[]")
            chaps = relevant_chapter_ids or sorted({e.get("chapter_id") for e in ev if e.get("chapter_id")})
            desc = (short_description or f"Evidence-backed curriculum mentor for {row['candidate_name']} in {sub_id.title()}.").strip()
            profile = {
                "persona_id": created_persona_id,
                "display_name": row["candidate_name"],
                "subject_id": sub_id,
                "persona_type": "chapter_specific" if chaps else "educational_specialist",
                "short_description": desc,
                "avatar_path": f"/avatars/{sub_id}/{created_persona_id}.svg",
                "relevant_chapter_ids": chaps,
                "evidence_chunk_ids": [e.get("chunk_id") for e in ev if e.get("chunk_id")],
                "enabled": True,
            }
            conn.execute(
                """
                INSERT OR REPLACE INTO persona_profiles
                (persona_id, subject_id, display_name, persona_type, short_description, avatar_path, approval_status, version, profile_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 'approved', 1, ?, ?)
                """,
                (
                    created_persona_id,
                    sub_id,
                    row["candidate_name"],
                    profile["persona_type"],
                    desc,
                    profile["avatar_path"],
                    json.dumps(profile, ensure_ascii=False),
                    now,
                ),
            )
            for ch in chaps:
                conn.execute(
                    "INSERT OR REPLACE INTO persona_permissions (persona_id, subject_id, chapter_id, allowed) VALUES (?, ?, ?, 1)",
                    (created_persona_id, sub_id, ch),
                )
        conn.commit()

    from backend.services.persona_manager import get_persona_manager
    get_persona_manager().load_catalogue()
    record_audit_log(reviewer_user_id, "review_persona_proposal", "persona_proposal", proposal_id, decision)
    return {"proposal_id": proposal_id, "status": decision, "persona_id": created_persona_id}
