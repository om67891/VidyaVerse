"""Curated 12-question live Groq verification through UnifiedOrchestrator (Standard IV History).

Runs against a disposable SQLite copy of data/production.db (never mutates the live DB).
Captures raw unedited student-facing answers, model used, citations, latency, and any error/quota state.
Outputs: reports/HISTORY_PART1/groq_checks.json
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SCRATCH = Path(r"C:\Users\spyte\.gemini\antigravity\brain\2c0ce469-6bb2-4c41-b225-8e9b0bd2cb1c\scratch")
SCRATCH.mkdir(parents=True, exist_ok=True)
TMP_DB = SCRATCH / "groq_checks.db"
shutil.copy2(ROOT / "data" / "production.db", TMP_DB)
os.environ["DATABASE_PATH"] = str(TMP_DB)

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.schemas_v2 import CanonicalChatRequest, ScopeSpec, UserProfile
from backend.services.orchestrator import get_orchestrator

OUT_PATH = ROOT / "reports" / "HISTORY_PART2" / "groq_checks_v2.json"

CHECKS = [
    ("G01", "history_chapter_01", None, "en", "What does Swaraj mean in simple words for a Class 4 student?"),
    ("G02", "history_chapter_02", None, "hi", "संत नामदेव ने पंजाब जाकर क्या संदेश दिया?"),
    ("G03", "history_chapter_04", "jijamata", "en", "Who was your husband and where was Shivaji born?"),
    ("G04", "history_chapter_06", None, "en", "In which year and temple was the oath of Swaraj taken?"),
    ("G05", "history_chapter_07", None, "en", "Why did Shivaji choose Fort Torana first, and what did he rename it?"),
    ("G06", "history_chapter_09", None, "en", "How did Jivaji Mahala save Shivaji at Pratapgad?"),
    ("G07", "history_chapter_10", None, "en", "Why was Ghodkhind renamed Pavan Khind?"),
    ("G08", "history_chapter_12", None, "en", "How many forts were handed over in the Treaty of Purandar and in which year?"),
    ("G09", "history_chapter_13", None, "en", "Where was young Sambhaji kept safe during the return from Agra?"),
    ("G10", "history_chapter_14", None, "en", "How did Tanaji's men climb the western cliff of Kondana according to our textbook?"),
    ("G11", "history_chapter_15", None, "en", "Why did Shivaji decide to hold a coronation in 1674?"),
    ("G12", "history_chapter_18", None, "en", "According to the Adnya-patra by Ramchandrapant Amatya, what were Shivaji's policies on cutting mango and jackfruit trees?"),
]


def main() -> None:
    if not settings.groq_api_key or settings.llm_provider != "groq":
        out = {
            "status": "BLOCKED",
            "reason": f"llm_provider={settings.llm_provider}, groq_configured={bool(settings.groq_api_key)}",
            "checks": [],
        }
        OUT_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(out))
        return

    # Find an existing student user_id or insert synthetic user on disposable DB copy
    with get_db_connection() as conn:
        row = conn.execute("SELECT user_id, username, display_name FROM users WHERE role='student' LIMIT 1").fetchone()
        if row:
            uid, uname, dname = row["user_id"], row["username"], row["display_name"]
        else:
            uid, uname, dname = "groq_probe_student", "groq_probe", "Probe Student"
            conn.execute(
                "INSERT INTO users(user_id, username, display_name, password_hash, role, standard, board_id, preferred_language, is_active, is_admin) VALUES(?,?,?,?,?,?,?,?,1,0)",
                (uid, uname, dname, "disabled", "student", 4, "maharashtra_ssc", "en"),
            )
            conn.commit()

    user = UserProfile(
        user_id=uid,
        username=uname,
        display_name=dname,
        role="student",
        school_id="demo_school",
        standard=4,
        board_id="maharashtra_ssc",
        preferred_language="en",
        is_admin=False,
        is_active=True,
    )

    orch = get_orchestrator()
    results = []
    ok_count = 0
    err_count = 0
    for gid, ch_id, persona_id, lang, question in CHECKS:
        if results:
            time.sleep(6.0)  # polite spacing to avoid Groq free-tier TPM 429
        t0 = time.perf_counter()
        try:
            req = CanonicalChatRequest(
                text=question,
                scope=ScopeSpec(
                    board_id="maharashtra_ssc",
                    standard=4,
                    subject_id="history",
                    chapter_id=ch_id,
                    launch_chapter_id=ch_id,
                    scope_type="chapter",
                ),
                persona_id=persona_id,
                language=lang,
                client_message_id=f"groq_{gid}_{uuid.uuid4().hex[:8]}",
            )
            resp = orch.process_turn(req=req, user=user, is_demo_manual=True)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            ans_parts = []
            for b in (resp.blocks or []):
                p = getattr(b, "payload", None) or {}
                if isinstance(p, dict):
                    txt = p.get("text") or p.get("markdown") or p.get("content") or p.get("body") or ""
                    if txt:
                        ans_parts.append(str(txt))
            ans = "\n".join(ans_parts).strip()
            if not ans and resp.blocks:
                ans = "\n".join(str(b.model_dump()) for b in resp.blocks[:2])[:1000]
            citations = [
                {
                    "chapter_id": c.chapter_id,
                    "printed_page": c.printed_page,
                    "physical_page": c.physical_page,
                    "source_id": c.source_id,
                }
                for c in (resp.citations or [])
            ]
            model_used = f"{resp.model_provider or ''}:{resp.model_id or ''}".strip(":")
            transport_ok = resp.status == "completed" and resp.error_code is None and bool(ans.strip())
            is_quota = resp.error_code == "QUOTA_EXHAUSTED"
            grounding_ok = transport_ok and len(citations) > 0
            if transport_ok:
                ok_count += 1
            else:
                err_count += 1
            results.append({
                "check_id": gid,
                "chapter_id": ch_id,
                "persona_id": persona_id,
                "speaker": resp.speaker_display_name,
                "language": lang,
                "question": question,
                "answer": ans,
                "model_used": model_used,
                "citations": citations,
                "latency_ms": ms,
                "resp_status": resp.status,
                "transport_status": "PASS" if transport_ok else ("BLOCKED_QUOTA" if is_quota else "FAIL"),
                "grounding_status": "PASS" if grounding_ok else ("BLOCKED_QUOTA" if is_quota else "FAIL_UNCITED"),
                "status": "PASS" if transport_ok else ("BLOCKED_QUOTA" if is_quota else "FAIL"),
                "error_code": resp.error_code,
                "error_message": resp.error_message,
            })
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000, 1)
            err_count += 1
            results.append({
                "check_id": gid,
                "chapter_id": ch_id,
                "persona_id": persona_id,
                "language": lang,
                "question": question,
                "answer": "",
                "error": f"{type(exc).__name__}: {str(exc)[:240]}",
                "latency_ms": ms,
                "status": "FAIL",
            })

    try:
        TMP_DB.unlink(missing_ok=True)
    except OSError:
        pass

    out = {
        "schema_version": "1.0",
        "provider": settings.llm_provider,
        "configured_model": settings.groq_model,
        "summary": {
            "total": len(CHECKS),
            "passed": ok_count,
            "failed": err_count,
        },
        "checks": results,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], indent=2))
    for r in results:
        print(f"{r['check_id']} [{r['status']}] {r['latency_ms']}ms cits={len(r.get('citations', []))} model={r.get('model_used')} err={r.get('error') or r.get('error_code')}")


if __name__ == "__main__":
    main()
