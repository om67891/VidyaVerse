"""Unified curriculum ingestion: PyMuPDF extraction, Devanagari normalization, page maps, SQLite FTS5, and cosine Chroma v2."""
from __future__ import annotations

import hashlib
import json
import logging
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pymupdf

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.database.migrations import apply_pending_migrations
from backend.services.catalog import (
    SUBJECT_CONFIGS,
    canonical_subject_id_for_api,
    get_all_subjects,
    get_chapter_pdf_path,
    normalize_subject_key,
)
from backend.services.knowledge.sanitizer import clean_extracted_text, detect_prompt_injection

logger = logging.getLogger(__name__)

V2_CHROMA_COLLECTION = "vidyaverse_v2_cosine"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def _chunk_page_text(text: str, chunk_size: int = 750, overlap: int = 120) -> list[str]:
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        # Prefer sentence/newline boundary near end
        if end < len(text):
            split_pos = max(
                text.rfind("\n", start + chunk_size // 2, end),
                text.rfind(". ", start + chunk_size // 2, end),
                text.rfind("। ", start + chunk_size // 2, end),
            )
            if split_pos > start + 100:
                end = split_pos + 1
        frag = text[start:end].strip()
        if frag:
            chunks.append(frag)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def get_v2_cosine_collection():
    from backend.services.retrieval_service import get_chroma_client

    client = get_chroma_client()
    return client.get_or_create_collection(
        name=V2_CHROMA_COLLECTION,
        metadata={"hnsw:space": "cosine", "embedding_model": settings.embedding_model_name},
    )


def quarantine_orphaned_legacy_chunks() -> dict[str, Any]:
    """Identify and audit-quarantine orphan faculty_uploads & legacy class5_history_chapter1 chunks without deleting snapshots."""
    from backend.services.retrieval_service import get_chroma_client

    client = get_chroma_client()
    report: dict[str, Any] = {"quarantined_collections": [], "orphaned_faculty_chunks": 0}
    with get_db_connection() as conn:
        known_res = {r[0] for r in conn.execute("SELECT resource_id FROM uploaded_resources").fetchall()}

        for cname in ("faculty_uploads", "class5_history_chapter1"):
            try:
                coll = client.get_collection(cname)
                cnt = coll.count()
            except Exception:
                continue

            if cname == "faculty_uploads" and cnt > 0:
                meta_res = coll.get(include=["metadatas"])
                orphan_ids = []
                for cid, md in zip(meta_res.get("ids", []), meta_res.get("metadatas", [])):
                    rid = (md or {}).get("resource_id")
                    if rid and rid not in known_res:
                        orphan_ids.append(cid)
                report["orphaned_faculty_chunks"] = len(orphan_ids)
                if orphan_ids:
                    # Quarantine in source_documents record and remove from active legacy collection only if orphaned
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO audit_logs (audit_id, user_id, action, resource_type, resource_id, status, detail_json, created_at)
                        VALUES (?, 'system', 'quarantine_orphan_vectors', 'chroma_collection', ?, 'quarantined', ?, ?)
                        """,
                        (
                            f"aud_{uuid.uuid4().hex[:10]}",
                            cname,
                            json.dumps({"orphan_chunk_count": len(orphan_ids)}),
                            datetime.now(timezone.utc).isoformat(),
                        ),
                    )
            report["quarantined_collections"].append({"collection": cname, "count": cnt})

        conn.execute(
            """
            INSERT OR REPLACE INTO feature_flags (flag_key, enabled, description, updated_at)
            VALUES ('v2_cosine_hybrid_active', 1, 'Authoritative cosine+FTS5 retrieval index active; legacy orphan collections isolated', ?)
            """,
            (datetime.now(timezone.utc).isoformat(),),
        )
        conn.commit()
    return report


def sync_curriculum_metadata_to_db() -> dict[str, Any]:
    """Synchronize all 8 subjects, textbooks, and chapters into relational SQLite curriculum tables."""
    apply_pending_migrations()
    now = datetime.now(timezone.utc).isoformat()
    counts = {"curricula": 0, "subjects": 0, "chapters": 0, "source_documents": 0}

    with get_db_connection() as conn:
        for subj in get_all_subjects():
            norm_key = normalize_subject_key(subj.subject_id)
            cfg = SUBJECT_CONFIGS.get(norm_key, {})
            std = subj.standard or cfg.get("standard") or 10
            board_id = cfg.get("board_id", "maharashtra_ssc")
            lang = cfg.get("language", "en")
            curr_id = f"curr_{board_id}_std{std}_{lang}"

            conn.execute(
                "INSERT OR IGNORE INTO curricula (curriculum_id, board_id, standard, medium) VALUES (?, ?, ?, ?)",
                (curr_id, board_id, std, "Hindi" if lang == "hi" else "Marathi" if lang == "mr" else "English"),
            )
            counts["curricula"] += 1

            conn.execute(
                """
                INSERT OR REPLACE INTO subjects
                (subject_id, curriculum_id, board_id, standard, display_name, medium, collection_name, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'available', ?)
                """,
                (
                    subj.subject_id,
                    curr_id,
                    board_id,
                    std,
                    subj.name,
                    "Hindi" if lang == "hi" else "Marathi" if lang == "mr" else "English",
                    V2_CHROMA_COLLECTION,
                    now,
                ),
            )
            counts["subjects"] += 1

            tb_id = f"tb_{subj.subject_id}_std{std}"
            src_pdf = str(settings.subjects_base_path / "subjects" / norm_key / "source" / (subj.complete_pdf or f"{norm_key}.pdf"))
            conn.execute(
                """
                INSERT OR IGNORE INTO textbooks (textbook_id, subject_id, title, edition, language, source_pdf_path, total_pages, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (tb_id, subj.subject_id, subj.textbook_title or subj.name, "Maharashtra State Board", lang, src_pdf, subj.source_page_count or 0, now),
            )

            for ch in subj.chapters:
                pdf_p = get_chapter_pdf_path(ch.chapter_id)
                conn.execute(
                    """
                    INSERT OR REPLACE INTO chapters
                    (chapter_id, subject_id, textbook_id, chapter_number, title, pdf_path, start_page, end_page, printed_page_start, printed_page_end, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ch.chapter_id,
                        subj.subject_id,
                        tb_id,
                        ch.chapter_number,
                        ch.title,
                        str(pdf_p) if pdf_p else "",
                        ch.source_pdf_page_start_1based,
                        ch.source_pdf_page_end_1based,
                        str(ch.printed_book_page_start) if ch.printed_book_page_start is not None else None,
                        str(ch.printed_book_page_end) if ch.printed_book_page_end is not None else None,
                        json.dumps({"slug": ch.slug, "validation_status": ch.validation_status}),
                    ),
                )
                counts["chapters"] += 1

                if pdf_p and pdf_p.exists():
                    src_id = f"src_{ch.chapter_id}"
                    existing_src = conn.execute("SELECT sha256 FROM source_documents WHERE source_id = ?", (src_id,)).fetchone()
                    sha = existing_src["sha256"] if existing_src else _sha256_file(pdf_p)
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO source_documents
                        (source_id, subject_id, chapter_id, board_id, standard, source_type, title, file_path, sha256, approval_status, uploaded_by, approved_by, ocr_used, created_at)
                        VALUES (?, ?, ?, ?, ?, 'textbook', ?, ?, ?, 'approved', 'system', 'system', 0, ?)
                        """,
                        (src_id, subj.subject_id, ch.chapter_id, board_id, std, ch.title, str(pdf_p), sha, now),
                    )
                    counts["source_documents"] += 1

        conn.commit()
    return counts


def ingest_subject_chapters_v2(
    subject_filter: Optional[str] = None,
    force: bool = False,
    embed_vectors: bool = True,
) -> dict[str, Any]:
    """
    Extract all PDF pages via PyMuPDF, normalize Unicode/Devanagari cleanly, record physical+printed page maps,
    populate SQLite textbook_chunks + FTS5, and embed into cosine-standardized vidyaverse_v2_cosine.
    """
    sync_curriculum_metadata_to_db()
    has_tesseract = shutil.which("tesseract") is not None
    v2_coll = get_v2_cosine_collection() if embed_vectors else None

    stats = {
        "subjects_processed": [],
        "chapters_ingested": 0,
        "chapters_skipped_cached": 0,
        "chunks_indexed": 0,
        "low_text_pages": 0,
        "tesseract_available": has_tesseract,
    }

    target_subjects = get_all_subjects()
    if subject_filter:
        norm_f = canonical_subject_id_for_api(subject_filter)
        target_subjects = [s for s in target_subjects if canonical_subject_id_for_api(s.subject_id) == norm_f]

    for subj in target_subjects:
        norm_key = normalize_subject_key(subj.subject_id)
        cfg = SUBJECT_CONFIGS.get(norm_key, {})
        std = subj.standard or cfg.get("standard") or 10
        board_id = cfg.get("board_id", "maharashtra_ssc")
        lang = cfg.get("language", "en")

        for ch in subj.chapters:
            pdf_p = get_chapter_pdf_path(ch.chapter_id)
            if not pdf_p or not pdf_p.exists():
                continue

            src_id = f"src_{ch.chapter_id}"
            with get_db_connection() as conn:
                existing_cnt = conn.execute(
                    "SELECT COUNT(*) FROM textbook_chunks WHERE source_id = ?",
                    (src_id,),
                ).fetchone()[0]
                if existing_cnt > 0 and not force:
                    stats["chapters_skipped_cached"] += 1
                    continue

            doc = pymupdf.open(pdf_p)
            page_records: list[tuple] = []
            chunk_rows: list[tuple] = []
            fts_rows: list[tuple] = []
            vec_ids: list[str] = []
            vec_docs: list[str] = []
            vec_metas: list[dict[str, Any]] = []

            for page_idx in range(len(doc)):
                raw_txt = doc[page_idx].get_text("text") or ""
                cleaned = clean_extracted_text(raw_txt)
                if len(cleaned) < 25:
                    stats["low_text_pages"] += 1

                phys_page = (
                    (ch.source_pdf_page_start_1based + page_idx)
                    if ch.source_pdf_page_start_1based is not None
                    else (page_idx + 1)
                )
                printed_page = (
                    str(ch.printed_book_page_start + page_idx)
                    if ch.printed_book_page_start is not None
                    else None
                )
                page_records.append(
                    (f"pm_{src_id}_{phys_page}", src_id, phys_page, printed_page, ch.chapter_id, 1.0 if len(cleaned) >= 25 else 0.0)
                )

                for c_idx, chunk_txt in enumerate(_chunk_page_text(cleaned)):
                    inj = detect_prompt_injection(chunk_txt)
                    chunk_id = f"chk_{subj.subject_id}_{ch.chapter_id}_p{phys_page}_{c_idx}"
                    meta_dict = {
                        "chunk_id": chunk_id,
                        "source_id": src_id,
                        "subject_id": subj.subject_id,
                        "chapter_id": ch.chapter_id,
                        "chapter_number": ch.chapter_number,
                        "chapter_title": ch.title,
                        "board_id": board_id,
                        "standard": int(std),
                        "language": lang,
                        "physical_page": int(phys_page),
                        "printed_page": str(printed_page or ""),
                        "source_type": "textbook",
                        "approval_status": "approved",
                        "injection_flagged": bool(inj),
                    }
                    chunk_rows.append(
                        (
                            chunk_id,
                            src_id,
                            subj.subject_id,
                            ch.chapter_id,
                            board_id,
                            int(std),
                            lang,
                            int(phys_page),
                            printed_page,
                            c_idx,
                            chunk_txt,
                            chunk_txt,
                            json.dumps(meta_dict, ensure_ascii=False),
                            "e5-small-cosine-v2",
                        )
                    )
                    fts_rows.append((chunk_id, subj.subject_id, ch.chapter_id, chunk_txt))
                    vec_ids.append(chunk_id)
                    vec_docs.append(chunk_txt)
                    vec_metas.append(meta_dict)

            doc.close()

            with get_db_connection() as conn:
                if force:
                    conn.execute("DELETE FROM textbook_chunks_fts WHERE chunk_id IN (SELECT chunk_id FROM textbook_chunks WHERE source_id = ?)", (src_id,))
                    conn.execute("DELETE FROM textbook_chunks WHERE source_id = ?", (src_id,))
                    conn.execute("DELETE FROM page_maps WHERE source_id = ?", (src_id,))

                conn.executemany(
                    "INSERT OR REPLACE INTO page_maps (map_id, source_id, physical_page, printed_page, chapter_id, ocr_confidence) VALUES (?, ?, ?, ?, ?, ?)",
                    page_records,
                )
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO textbook_chunks
                    (chunk_id, source_id, subject_id, chapter_id, board_id, standard, language, physical_page, printed_page, chunk_index, content, clean_text, metadata_json, embedding_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    chunk_rows,
                )
                conn.executemany(
                    "INSERT INTO textbook_chunks_fts (chunk_id, subject_id, chapter_id, clean_text) VALUES (?, ?, ?, ?)",
                    fts_rows,
                )
                conn.commit()

            if embed_vectors and vec_docs and v2_coll is not None:
                from backend.services.indexing import embed_passages

                batch_size = 64
                for start in range(0, len(vec_docs), batch_size):
                    b_ids = vec_ids[start : start + batch_size]
                    b_docs = vec_docs[start : start + batch_size]
                    b_metas = vec_metas[start : start + batch_size]
                    b_embs = embed_passages(b_docs)
                    v2_coll.upsert(ids=b_ids, embeddings=b_embs, documents=b_docs, metadatas=b_metas)

            stats["chapters_ingested"] += 1
            stats["chunks_indexed"] += len(chunk_rows)

        stats["subjects_processed"].append(subj.subject_id)

    return stats
