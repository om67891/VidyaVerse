"""Hybrid FTS5 + Cosine ChromaDB RRF Retriever with Evidence Gate and Citation Verification."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from backend.config import settings
from backend.core.security import sanitize_log_text
from backend.database.connection import get_db_connection
from backend.schemas_v2 import CitationItem
from backend.services.catalog import canonical_subject_id_for_api
from backend.services.knowledge.entity_graph import lookup_entity_facts
from backend.services.knowledge.ingestion import V2_CHROMA_COLLECTION, get_v2_cosine_collection
from backend.services.knowledge.sanitizer import sanitize_evidence_text

_logger = logging.getLogger(__name__)

_OVERVIEW_TERMS = (
    "main topic",
    "main topics",
    "summary",
    "summarise",
    "summarize",
    "overview",
    "importance",
    "why important",
    "what is this chapter about",
    "key takeaway",
)


def _is_overview_query(query: str) -> bool:
    q = (query or "").lower()
    return any(t in q for t in _OVERVIEW_TERMS)


def _fts_safe_query(query: str) -> str:
    """Extract clean unicode word tokens joined by OR so punctuation/Devanagari never breaks FTS5 MATCH."""
    tokens = re.findall(r"[\w\u0900-\u097F]{2,}", query or "", flags=re.UNICODE)
    # Deduplicate preserving order, drop common English stopwords so lexical match stays sharp
    stop = {"the", "is", "are", "was", "were", "what", "who", "when", "where", "why", "how", "and", "for", "with", "from", "about", "this", "that", "your", "you"}
    filtered = []
    seen = set()
    for t in tokens:
        tl = t.lower()
        if tl in stop or tl in seen:
            continue
        seen.add(tl)
        filtered.append(f'"{t}"')
    if not filtered:
        # Fall back to all tokens if everything was short/stopword
        filtered = [f'"{t}"' for t in tokens[:6]]
    return " OR ".join(filtered[:10])


def _cosine_sim_from_distance(distance: float, space: str = "cosine") -> float:
    if space == "l2":
        # Unit-normalized vectors: squared_l2 = 2 * cosine_distance -> cosine_sim = 1 - d/2
        return max(0.0, min(1.0, 1.0 - (distance / 2.0)))
    return max(0.0, min(1.0, 1.0 - distance))


class HybridRetriever:
    def retrieve(
        self,
        query: str,
        subject_id: str,
        chapter_id: Optional[str] = None,
        board_id: Optional[str] = None,
        standard: Optional[int] = None,
        classroom_id: Optional[str] = None,
        persona_id: Optional[str] = None,
        top_k: int = 6,
        user_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Execute scope-isolated FTS5 + Cosine Vector RRF retrieval over approved textbook & faculty sources.
        Returns: {chunks, citations, entity_facts, evidence_sufficient, used_overview, used_relaxed_retry}
        """
        api_sub = canonical_subject_id_for_api(subject_id)
        exact_chapter = chapter_id.strip() if chapter_id else None
        is_overview = _is_overview_query(query)

        # ── 1. Vector retrieval (vidyaverse_v2_cosine) ─────────────────────
        vec_hits: dict[str, dict[str, Any]] = {}
        vec_order: list[str] = []
        vector_error: Optional[str] = None
        fts_error: Optional[str] = None
        try:
            from backend.services.retrieval_service import embed_query_e5

            q_vec = embed_query_e5(query)
            where_clauses: list[dict[str, Any]] = [
                {"subject_id": api_sub},
                {"approval_status": "approved"},
            ]
            if exact_chapter:
                where_clauses.append({"chapter_id": exact_chapter})
            if board_id:
                where_clauses.append({"board_id": board_id})
            if standard is not None:
                where_clauses.append({"standard": int(standard)})

            where_filter: dict[str, Any] = where_clauses[0] if len(where_clauses) == 1 else {"$and": where_clauses}
            coll = get_v2_cosine_collection()
            if coll.count() > 0:
                res = coll.query(
                    query_embeddings=[q_vec],
                    n_results=max(top_k * 3, 12),
                    where=where_filter,
                    include=["documents", "metadatas", "distances"],
                )
                ids = (res.get("ids") or [[]])[0]
                docs = (res.get("documents") or [[]])[0]
                metas = (res.get("metadatas") or [[]])[0]
                dists = (res.get("distances") or [[]])[0]
                for cid, doc, md, dist in zip(ids, docs, metas, dists):
                    sim = _cosine_sim_from_distance(float(dist), "cosine")
                    vec_hits[cid] = {
                        "chunk_id": cid,
                        "content": sanitize_evidence_text(doc or ""),
                        "metadata": md or {},
                        "cosine_sim": round(sim, 4),
                        "fts_rank": None,
                        "vec_rank": len(vec_order) + 1,
                    }
                    vec_order.append(cid)
        except Exception as exc:
            vector_error = sanitize_log_text(f"{type(exc).__name__}: {exc}")
            _logger.warning("HybridRetriever vector retrieval degraded: %s", vector_error)

        # ── 2. SQLite FTS5 lexical search ──────────────────────────────────
        fts_hits: dict[str, dict[str, Any]] = {}
        fts_order: list[str] = []
        fts_q = _fts_safe_query(query)
        if fts_q:
            with get_db_connection() as conn:
                sql = """
                    SELECT tc.chunk_id, tc.source_id, tc.subject_id, tc.chapter_id, tc.board_id, tc.standard,
                           tc.physical_page, tc.printed_page, tc.content, tc.metadata_json,
                           bm25(textbook_chunks_fts) AS bm25_score
                    FROM textbook_chunks_fts
                    JOIN textbook_chunks tc ON tc.chunk_id = textbook_chunks_fts.chunk_id
                    JOIN source_documents sd ON sd.source_id = tc.source_id
                    WHERE textbook_chunks_fts MATCH ?
                      AND tc.subject_id = ?
                      AND sd.approval_status = 'approved'
                """
                params: list[Any] = [fts_q, api_sub]
                if exact_chapter:
                    sql += " AND tc.chapter_id = ?"
                    params.append(exact_chapter)
                if board_id:
                    sql += " AND tc.board_id = ?"
                    params.append(board_id)
                if standard is not None:
                    sql += " AND tc.standard = ?"
                    params.append(int(standard))
                sql += " ORDER BY bm25_score ASC LIMIT ?"
                params.append(max(top_k * 3, 12))
                try:
                    for idx, r in enumerate(conn.execute(sql, tuple(params)).fetchall(), 1):
                        cid = r["chunk_id"]
                        md = json.loads(r["metadata_json"]) if r["metadata_json"] else {}
                        fts_hits[cid] = {
                            "chunk_id": cid,
                            "content": sanitize_evidence_text(r["content"]),
                            "metadata": md,
                            "cosine_sim": vec_hits.get(cid, {}).get("cosine_sim", 0.0),
                            "fts_rank": idx,
                            "vec_rank": vec_hits.get(cid, {}).get("vec_rank"),
                        }
                        fts_order.append(cid)
                except Exception as exc:
                    fts_error = sanitize_log_text(f"{type(exc).__name__}: {exc}")
                    _logger.warning("HybridRetriever FTS5 search degraded: %s", fts_error)

        # ── 3. Approved faculty uploads (scope-checked, never orphan/pending) ──
        try:
            from backend.services.retrieval_service import get_chroma_client, embed_query_e5

            with get_db_connection() as conn:
                approved_res_rows = conn.execute(
                    """
                    SELECT resource_id, chapter_id, chapter_name, original_filename, classroom_id, board_id, standard
                    FROM uploaded_resources
                    WHERE subject_id = ? AND processing_status = 'indexed'
                      AND COALESCE(review_status, 'pending') = 'approved'
                    """,
                    (api_sub,),
                ).fetchall()
                allowed_rids = set()
                res_lookup: dict[str, dict[str, Any]] = {}
                enrolled = {row[0] for row in conn.execute(
                    "SELECT classroom_id FROM classroom_enrollments WHERE student_id = ?", (user_id,)
                )}
                for r in approved_res_rows:
                    if not r["classroom_id"] or r["classroom_id"] not in enrolled:
                        continue
                    if exact_chapter and r["chapter_id"] != exact_chapter:
                        continue
                    if board_id and r["board_id"] and r["board_id"] != board_id:
                        continue
                    if standard is not None and r["standard"] and int(r["standard"]) != int(standard):
                        continue
                    if classroom_id and r["classroom_id"] and r["classroom_id"] != classroom_id:
                        continue
                    allowed_rids.add(r["resource_id"])
                    res_lookup[r["resource_id"]] = dict(r)

            if allowed_rids:
                fcoll = get_chroma_client().get_or_create_collection(settings.faculty_collection_name)
                if fcoll.count() > 0:
                    q_vec = embed_query_e5(query)
                    fres = fcoll.query(
                        query_embeddings=[q_vec],
                        n_results=min(10, fcoll.count()),
                        where={"resource_id": {"$in": list(allowed_rids)}},
                        include=["documents", "metadatas", "distances"],
                    )
                    faculty_rank = 0
                    for cid, doc, md, dist in zip(
                        (fres.get("ids") or [[]])[0],
                        (fres.get("documents") or [[]])[0],
                        (fres.get("metadatas") or [[]])[0],
                        (fres.get("distances") or [[]])[0],
                    ):
                        sim = _cosine_sim_from_distance(float(dist), "cosine")
                        md = dict(md or {})
                        # The notes collection has no SQLite FTS row. Rank lexical overlap
                        # independently so a strong note can compete with dual-indexed books.
                        terms = set(re.findall(r"\w{4,}",query.casefold()))
                        words = set(re.findall(r"\w{4,}",(doc or "").casefold()))
                        overlap = len(terms & words) / len(terms) if terms else 0
                        faculty_rank += 1
                        md["source_type"] = "faculty_approved"
                        vec_hits[cid] = {
                            "chunk_id": cid,
                            "content": sanitize_evidence_text(doc or ""),
                            "metadata": md,
                            "cosine_sim": round(sim, 4),
                            "fts_rank": faculty_rank if overlap >= 0.6 else None,
                            "vec_rank": faculty_rank,
                        }
                        vec_order.append(cid)
        except Exception as exc:
            vector_error = sanitize_log_text(f"{type(exc).__name__}: {exc}")
            _logger.warning("HybridRetriever vector retrieval degraded: %s", vector_error)

        # ── 4. Reciprocal Rank Fusion (RRF) ────────────────────────────────
        all_ids = set(vec_hits.keys()) | set(fts_hits.keys())
        fused: list[dict[str, Any]] = []
        k_rrf = 60.0
        for cid in all_ids:
            base = dict(vec_hits.get(cid) or fts_hits[cid])
            vr = vec_hits[cid]["vec_rank"] if cid in vec_hits else None
            fr = fts_hits[cid]["fts_rank"] if cid in fts_hits else base.get("fts_rank")
            rrf_score = (1.0 / (k_rrf + vr) if vr else 0.0) + (1.0 / (k_rrf + fr) if fr else 0.0)
            sim = float(base.get("cosine_sim") or 0.0)
            # Small bonus when vector cosine similarity is strong
            base["rrf_score"] = round(rrf_score + 0.015 * sim, 6)
            fused.append(base)

        fused.sort(key=lambda x: x["rrf_score"], reverse=True)

        # ── 5. Overview coverage retrieval if summarizing chapter/subject ──
        if is_overview:
            with get_db_connection() as conn:
                ov_sql = """
                    SELECT tc.chunk_id, tc.source_id, tc.subject_id, tc.chapter_id, tc.physical_page, tc.printed_page, tc.content, tc.metadata_json
                    FROM textbook_chunks tc
                    JOIN source_documents sd ON sd.source_id = tc.source_id
                    WHERE tc.subject_id = ? AND sd.approval_status = 'approved'
                """
                ov_params: list[Any] = [api_sub]
                if exact_chapter:
                    ov_sql += " AND tc.chapter_id = ? AND tc.chunk_index = 0 ORDER BY tc.physical_page ASC LIMIT 8"
                    ov_params.append(exact_chapter)
                else:
                    ov_sql += " AND tc.chunk_index = 0 ORDER BY tc.chapter_id ASC, tc.physical_page ASC LIMIT 10"
                ov_rows = conn.execute(ov_sql, tuple(ov_params)).fetchall()
                existing_cids = {x["chunk_id"] for x in fused}
                for r in ov_rows:
                    if r["chunk_id"] not in existing_cids:
                        md = json.loads(r["metadata_json"]) if r["metadata_json"] else {}
                        fused.append(
                            {
                                "chunk_id": r["chunk_id"],
                                "content": sanitize_evidence_text(r["content"]),
                                "metadata": md,
                                "cosine_sim": 0.65,
                                "rrf_score": 0.02,
                            }
                        )

        # ── 6. Evidence sufficiency & single relaxed re-retrieval ──────────
        used_relaxed = False
        top_sim = max((float(x.get("cosine_sim") or 0.0) for x in fused), default=0.0)
        if not is_overview and (not fused or (top_sim < settings.rag_min_cosine_similarity and not fts_order)):
            # Retry once with broader substring LIKE match in textbook_chunks (non-authoritative fallback)
            tokens = [t for t in re.findall(r"[\w\u0900-\u097F]{4,}", query or "") if t.lower() not in {"what", "explain", "about", "tell"}]
            if tokens:
                used_relaxed = True
                with get_db_connection() as conn:
                    r_sql = """
                        SELECT tc.chunk_id, tc.content, tc.metadata_json
                        FROM textbook_chunks tc
                        JOIN source_documents sd ON sd.source_id = tc.source_id
                        WHERE tc.subject_id = ? AND sd.approval_status = 'approved' AND tc.content LIKE ?
                    """
                    r_params: list[Any] = [api_sub, f"%{tokens[0]}%"]
                    if exact_chapter:
                        r_sql += " AND tc.chapter_id = ?"
                        r_params.append(exact_chapter)
                    r_sql += " LIMIT 4"
                    for r in conn.execute(r_sql, tuple(r_params)).fetchall():
                        if r["chunk_id"] not in {x["chunk_id"] for x in fused}:
                            md = json.loads(r["metadata_json"]) if r["metadata_json"] else {}
                            fused.append(
                                {
                                    "chunk_id": r["chunk_id"],
                                    "content": sanitize_evidence_text(r["content"]),
                                    "metadata": md,
                                    "cosine_sim": 0.52,
                                    "rrf_score": 0.012,
                                }
                            )

        selected = fused[:top_k]
        # Filter out genuinely weak unrelated vector matches unless FTS or overview matched
        if not is_overview:
            selected = [
                item
                for item in selected
                if float(item.get("cosine_sim") or 0.0) >= 0.45 or item.get("fts_rank") is not None or used_relaxed
            ]

        # Check vector hits against current SQL permissions, including revoked documents.
        allowed = []
        with get_db_connection() as conn:
            for item in selected:
                md = item["metadata"]
                if md.get("source_type") == "faculty_approved":
                    if md.get("resource_id") in allowed_rids:
                        allowed.append(item)
                    continue
                row = conn.execute("""
                    SELECT tc.* FROM textbook_chunks tc JOIN source_documents sd ON sd.source_id=tc.source_id
                    WHERE tc.chunk_id=? AND tc.subject_id=? AND sd.approval_status='approved' AND sd.classroom_id IS NULL
                """, (item["chunk_id"], api_sub)).fetchone()
                if not row or (exact_chapter and row["chapter_id"] != exact_chapter):
                    continue
                if (standard and row["standard"] != standard) or (board_id and row["board_id"] != board_id):
                    continue
                md.update({k: row[k] for k in ("chapter_id", "source_id", "physical_page", "printed_page")})
                item["content"] = sanitize_evidence_text(row["content"])
                allowed.append(item)
        selected = allowed
        entity_facts = lookup_entity_facts(query=query, subject_id=api_sub, persona_id=persona_id)

        entity_facts = [f for f in entity_facts if f.get("evidence_chunk_id") and
                        (not exact_chapter or f.get("chapter_id") == exact_chapter)]
        # Deduplicate real source pages when building CitationItems
        citations: list[CitationItem] = []
        seen_pages: set[tuple[str, Any]] = set()
        for idx, item in enumerate(selected, 1):
            md = item.get("metadata") or {}
            src_id = str(md.get("source_id") or md.get("resource_id") or "textbook")
            phys_p = md.get("physical_page") or md.get("page_number") or md.get("pdf_page")
            page_key = (src_id, phys_p)
            if page_key in seen_pages:
                continue
            seen_pages.add(page_key)
            cid = item["chunk_id"]
            citations.append(
                CitationItem(
                    evidence_id=f"EV_{idx}",
                    chunk_id=cid,
                    source_id=src_id,
                    title=str(md.get("chapter_title") or md.get("chapter_name") or "Textbook Reference"),
                    book_edition=f"Std {md.get('standard', '')} ({md.get('board_id', 'SSC')})".strip(),
                    chapter_id=md.get("chapter_id"),
                    chapter_title=md.get("chapter_title") or md.get("chapter_name"),
                    physical_page=int(phys_p) if phys_p is not None else None,
                    printed_page=str(md.get("printed_page")) if md.get("printed_page") else None,
                    score=float(item.get("cosine_sim") or 0.0),
                    snippet=(item.get("content") or "")[:240],
                    preview_url=f"/api/citations/{cid}/preview",
                    source_type="faculty_approved" if md.get("source_type") == "faculty_approved" else "textbook",
                )
            )

        retrieval_error: Optional[str] = None
        if vector_error and not selected:
            retrieval_error = vector_error
        elif vector_error and fts_error and not selected:
            retrieval_error = f"{vector_error}; {fts_error}"

        evidence_ok = bool(selected or entity_facts)
        return {
            "chunks": selected,
            "citations": citations,
            "entity_facts": entity_facts,
            "evidence_sufficient": evidence_ok,
            "used_overview": is_overview,
            "used_relaxed_retry": used_relaxed,
            "retrieval_degraded": bool(vector_error or fts_error),
            "vector_error": vector_error,
            "fts_error": fts_error,
            "retrieval_error": retrieval_error,
        }


_retriever: Optional[HybridRetriever] = None


def get_hybrid_retriever() -> HybridRetriever:
    global _retriever
    if _retriever is None:
        _retriever = HybridRetriever()
    return _retriever
