"""
Strict Chapter-Wise Embedding Loader & In-Memory LRU Cache.

Whenever a student opens or chats inside a chapter-scoped conversation:
- Loads ALL approved embeddings (ids, documents, metadatas, float32 vectors) for that exact
  (subject_id, chapter_id, board_id, standard) from ChromaDB `vidyaverse_v2_cosine`.
- Cross-verifies every chunk against SQLite `textbook_chunks` JOIN `source_documents`
  so revoked, draft, or foreign-chapter chunks can never enter the chapter context.
- Provides exact vectorized cosine similarity scoring (`matrix @ query_vec`) across 100% of
  loaded chapter embeddings — zero approximate HNSW misses and zero cross-chapter leakage.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.services.catalog import canonical_subject_id_for_api, get_chapter, get_chapter_pdf_path
from backend.services.knowledge.sanitizer import clean_extracted_text, sanitize_evidence_text

_logger = logging.getLogger(__name__)

_DEFAULT_MAX_CACHED_CHAPTERS = 48


@dataclass
class ChapterEmbeddingBundle:
    subject_id: str
    chapter_id: str
    board_id: str
    standard: Optional[int]
    chunk_ids: list[str]
    documents: list[str]
    metadatas: list[dict[str, Any]]
    embedding_matrix: np.ndarray  # shape (N, D) float32, L2-normalized rows
    total_chars: int
    source_fingerprint: tuple[int, str]
    loaded_at: float = field(default_factory=time.monotonic)
    id_to_index: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.id_to_index = {cid: idx for idx, cid in enumerate(self.chunk_ids)}

    @property
    def chunk_count(self) -> int:
        return len(self.chunk_ids)

    @property
    def embedding_count(self) -> int:
        if self.embedding_matrix.size == 0:
            return 0
        return int(self.embedding_matrix.shape[0])

    @property
    def embedding_dim(self) -> int:
        if self.embedding_matrix.ndim != 2 or self.embedding_matrix.size == 0:
            return 0
        return int(self.embedding_matrix.shape[1])

    def status_dict(
        self,
        cache_hit: bool = False,
        faculty_chunks: int = 0,
        action: str = "loaded",
        generated_embeddings: int = 0,
        pdf_source: Optional[str] = None,
        page_range: Optional[str] = None,
    ) -> dict[str, Any]:
        return {
            "loaded": True,
            "retrieval_mode": "chapter_full",
            "action": action,
            "generated_embeddings": int(generated_embeddings),
            "pdf_source": pdf_source,
            "page_range": page_range,
            "subject_id": self.subject_id,
            "chapter_id": self.chapter_id,
            "board_id": self.board_id,
            "standard": self.standard,
            "chunk_count": self.chunk_count,
            "embedding_count": self.embedding_count,
            "embedding_dim": self.embedding_dim,
            "faculty_chunk_count": int(faculty_chunks),
            "total_chars": self.total_chars,
            "cache_hit": bool(cache_hit),
            "strict_chapter_isolation": True,
        }


def _compute_sql_fingerprint(
    subject_id: str,
    chapter_id: str,
    board_id: Optional[str],
    standard: Optional[int],
) -> tuple[int, str]:
    sql = """
        SELECT COUNT(*) AS cnt, COALESCE(MAX(tc.chunk_id), '') AS max_id
        FROM textbook_chunks tc
        JOIN source_documents sd ON sd.source_id = tc.source_id
        WHERE tc.subject_id = ?
          AND tc.chapter_id = ?
          AND sd.approval_status = 'approved'
          AND sd.classroom_id IS NULL
    """
    params: list[Any] = [subject_id, chapter_id]
    if board_id:
        sql += " AND tc.board_id = ?"
        params.append(board_id)
    if standard is not None:
        sql += " AND tc.standard = ?"
        params.append(int(standard))
    with get_db_connection() as conn:
        row = conn.execute(sql, tuple(params)).fetchone()
    return (int(row["cnt"] or 0), str(row["max_id"] or ""))


def _load_approved_sql_chunks(
    subject_id: str,
    chapter_id: str,
    board_id: Optional[str],
    standard: Optional[int],
) -> list[dict[str, Any]]:
    sql = """
        SELECT tc.chunk_id, tc.source_id, tc.subject_id, tc.chapter_id, tc.board_id, tc.standard,
               tc.physical_page, tc.printed_page, tc.chunk_index, tc.content, tc.metadata_json
        FROM textbook_chunks tc
        JOIN source_documents sd ON sd.source_id = tc.source_id
        WHERE tc.subject_id = ?
          AND tc.chapter_id = ?
          AND sd.approval_status = 'approved'
          AND sd.classroom_id IS NULL
    """
    params: list[Any] = [subject_id, chapter_id]
    if board_id:
        sql += " AND tc.board_id = ?"
        params.append(board_id)
    if standard is not None:
        sql += " AND tc.standard = ?"
        params.append(int(standard))
    sql += " ORDER BY tc.physical_page ASC, tc.chunk_index ASC"
    with get_db_connection() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        md = json.loads(r["metadata_json"]) if r["metadata_json"] else {}
        md.update(
            {
                "chunk_id": r["chunk_id"],
                "source_id": r["source_id"],
                "subject_id": r["subject_id"],
                "chapter_id": r["chapter_id"],
                "board_id": r["board_id"],
                "standard": int(r["standard"]) if r["standard"] is not None else standard,
                "physical_page": r["physical_page"],
                "printed_page": str(r["printed_page"] or ""),
                "chunk_index": int(r["chunk_index"] or 0),
                "source_type": "textbook",
                "approval_status": "approved",
            }
        )
        out.append(
            {
                "chunk_id": r["chunk_id"],
                "content": sanitize_evidence_text(r["content"] or ""),
                "metadata": md,
            }
        )
    return out


class ChapterEmbeddingCache:
    """Thread-safe LRU cache holding all approved embeddings for active chapter chats."""

    def __init__(self, max_chapters: int = _DEFAULT_MAX_CACHED_CHAPTERS) -> None:
        self._max_chapters = max(4, int(max_chapters))
        self._lock = threading.Lock()
        self._cache: OrderedDict[tuple[str, str, str, Optional[int]], ChapterEmbeddingBundle] = OrderedDict()

    def invalidate_chapter(self, subject_id: str, chapter_id: str) -> None:
        api_sub = canonical_subject_id_for_api(subject_id)
        with self._lock:
            keys = [k for k in self._cache if k[0] == api_sub and k[1] == chapter_id]
            for k in keys:
                self._cache.pop(k, None)

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

    def get_or_load_chapter_embeddings(
        self,
        subject_id: str,
        chapter_id: str,
        board_id: Optional[str] = "maharashtra_ssc",
        standard: Optional[int] = None,
        force_reload: bool = False,
    ) -> tuple[ChapterEmbeddingBundle, bool]:
        """
        Return (ChapterEmbeddingBundle, cache_hit) containing ALL approved textbook embeddings
        and verified documents strictly isolated to (subject_id, chapter_id, board_id, standard).
        """
        api_sub = canonical_subject_id_for_api(subject_id)
        exact_ch = (chapter_id or "").strip()
        if not exact_ch:
            raise ValueError("chapter_id is required for strict chapter embedding loading.")
        eff_board = (board_id or "maharashtra_ssc").strip()
        eff_std = int(standard) if standard is not None else None
        key = (api_sub, exact_ch, eff_board, eff_std)

        fp = _compute_sql_fingerprint(api_sub, exact_ch, eff_board, eff_std)

        if not force_reload:
            with self._lock:
                existing = self._cache.get(key)
                if existing is not None and existing.source_fingerprint == fp:
                    self._cache.move_to_end(key)
                    return existing, True

        # Load verified approved SQL chunks first (authoritative permission source)
        sql_chunks = _load_approved_sql_chunks(api_sub, exact_ch, eff_board, eff_std)
        sql_map = {item["chunk_id"]: item for item in sql_chunks}

        vec_map: dict[str, list[float]] = {}
        try:
            from backend.services.knowledge.ingestion import get_v2_cosine_collection

            where_clauses: list[dict[str, Any]] = [
                {"subject_id": api_sub},
                {"chapter_id": exact_ch},
                {"approval_status": "approved"},
            ]
            if eff_board:
                where_clauses.append({"board_id": eff_board})
            if eff_std is not None:
                where_clauses.append({"standard": eff_std})

            coll = get_v2_cosine_collection()
            if coll.count() > 0:
                res = coll.get(
                    where={"$and": where_clauses},
                    include=["metadatas", "embeddings"],
                )
                r_ids = res.get("ids") or []
                r_metas = res.get("metadatas") or []
                r_embs = res.get("embeddings")
                if r_embs is None:
                    r_embs = []
                for idx, cid in enumerate(r_ids):
                    md = r_metas[idx] if idx < len(r_metas) else {}
                    # Double-check strict chapter & subject isolation even on vector rows
                    if cid not in sql_map:
                        continue
                    if (md or {}).get("chapter_id") != exact_ch or (md or {}).get("subject_id") != api_sub:
                        continue
                    if idx < len(r_embs) and r_embs[idx] is not None:
                        vec_map[cid] = r_embs[idx]
        except Exception as exc:
            _logger.warning("ChapterEmbeddingCache vector load degraded for %s/%s: %s", api_sub, exact_ch, exc)

        # Keep chunks ordered by page & chunk_index; keep aligned embedding rows for chunks with vectors
        chunk_ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []
        aligned_vecs: list[np.ndarray] = []

        # Put embedded chunks first in page order. If canonical embedded vectors exist for this
        # chapter, skip unembedded duplicate mirror source_ids (e.g. legacy src_history_* alongside
        # authoritative src_std4_history_*) while keeping any genuinely new SQL-only chunks.
        ordered_items = [item for item in sql_chunks if item["chunk_id"] in vec_map]
        if ordered_items:
            embedded_sources = {item["metadata"].get("source_id") for item in ordered_items}
            embedded_pages = {
                (item["metadata"].get("physical_page"), item["metadata"].get("chunk_index"))
                for item in ordered_items
            }
            sql_only_items = [
                item
                for item in sql_chunks
                if item["chunk_id"] not in vec_map
                and item["metadata"].get("source_id") in embedded_sources
                and (item["metadata"].get("physical_page"), item["metadata"].get("chunk_index")) not in embedded_pages
            ]
        else:
            sql_only_items = list(sql_chunks)

        for item in ordered_items:
            cid = item["chunk_id"]
            v = np.asarray(vec_map[cid], dtype=np.float32)
            norm = float(np.linalg.norm(v))
            if norm > 0.0:
                v = v / norm
            chunk_ids.append(cid)
            documents.append(item["content"])
            metadatas.append(item["metadata"])
            aligned_vecs.append(v)

        for item in sql_only_items:
            chunk_ids.append(item["chunk_id"])
            documents.append(item["content"])
            metadatas.append(item["metadata"])

        if aligned_vecs:
            emb_matrix = np.vstack(aligned_vecs).astype(np.float32, copy=False)
        else:
            emb_matrix = np.empty((0, 0), dtype=np.float32)

        total_chars = sum(len(d) for d in documents)
        bundle = ChapterEmbeddingBundle(
            subject_id=api_sub,
            chapter_id=exact_ch,
            board_id=eff_board,
            standard=eff_std,
            chunk_ids=chunk_ids,
            documents=documents,
            metadatas=metadatas,
            embedding_matrix=emb_matrix,
            total_chars=total_chars,
            source_fingerprint=fp,
        )

        with self._lock:
            self._cache[key] = bundle
            self._cache.move_to_end(key)
            while len(self._cache) > self._max_chapters:
                self._cache.popitem(last=False)

        return bundle, False

    def score_all_embeddings(
        self,
        bundle: ChapterEmbeddingBundle,
        query_embedding: list[float] | np.ndarray,
    ) -> list[tuple[int, float]]:
        """
        Compute exact cosine similarity against ALL loaded embeddings in `bundle`.
        Returns list of (chunk_idx, cosine_sim) sorted highest to lowest.
        """
        if bundle.embedding_matrix.size == 0 or bundle.embedding_matrix.ndim != 2:
            return []
        q = np.asarray(query_embedding, dtype=np.float32)
        if q.shape[0] != bundle.embedding_matrix.shape[1]:
            return []
        q_norm = float(np.linalg.norm(q))
        if q_norm > 0.0:
            q = q / q_norm
        sims = bundle.embedding_matrix @ q
        order = np.argsort(-sims)
        return [(int(idx), float(max(0.0, min(1.0, sims[idx])))) for idx in order]


def _chunk_chapter_text(text: str, chunk_size: int = 750, overlap: int = 120) -> list[str]:
    cleaned = clean_extracted_text(text or "")
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        if end < len(cleaned):
            split_pos = max(
                cleaned.rfind("\n", start + chunk_size // 2, end),
                cleaned.rfind(". ", start + chunk_size // 2, end),
                cleaned.rfind("। ", start + chunk_size // 2, end),
            )
            if split_pos > start + 100:
                end = split_pos + 1
        frag = cleaned[start:end].strip()
        if frag:
            chunks.append(frag)
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def _resolve_chapter_pdf_and_pages(
    subject_id: str,
    chapter_id: str,
) -> tuple[Optional[Path], Optional[int], Optional[int], Optional[int], str, str, int, int]:
    """
    Resolve (pdf_path, pdf_start_1b, pdf_end_1b, printed_start, edition, language, chapter_number, standard)
    for a chapter. Checks Standard IV textbook manifest first, then split chapter PDFs.
    """
    api_sub = canonical_subject_id_for_api(subject_id)
    ch_obj = get_chapter(chapter_id)
    title_std = int(ch_obj.standard) if (ch_obj and getattr(ch_obj, "standard", None)) else 4
    ch_num = int(ch_obj.chapter_number) if ch_obj else 1
    lang = "mr" if api_sub == "marathi" else "hi" if api_sub == "hindi" else "en"
    edition = "Balbharati"

    # 1. Standard IV full textbook PDF + page range from manifest.json
    if settings.std4_manifest_path.exists():
        try:
            manifest = json.loads(settings.std4_manifest_path.read_text(encoding="utf-8"))
            for subj in manifest.get("subjects") or []:
                skey = canonical_subject_id_for_api(subj.get("subject_key") or "")
                if skey != api_sub:
                    continue
                complete_pdf = subj.get("complete_pdf") or f"{skey}.pdf"
                pdf_path = settings.std4_textbooks_dir / complete_pdf
                lang = str(subj.get("language") or lang)
                edition = str(subj.get("edition") or edition)
                for c in subj.get("chapters") or []:
                    if c.get("chapter_id") == chapter_id and pdf_path.exists():
                        return (
                            pdf_path,
                            int(c["source_pdf_page_start_1based"]),
                            int(c["source_pdf_page_end_1based"]),
                            int(c["printed_book_page_start"]) if c.get("printed_book_page_start") is not None else 1,
                            str(c.get("edition") or edition),
                            lang,
                            int(c.get("chapter_number") or ch_num),
                            int(c.get("standard") or 4),
                        )
        except Exception as exc:
            _logger.warning("Failed reading std4 manifest for %s: %s", chapter_id, exc)

    # 2. Fallback to split chapter PDF path if present
    split_pdf = get_chapter_pdf_path(chapter_id)
    if split_pdf and split_pdf.exists():
        return (
            split_pdf,
            1,
            None,
            int(ch_obj.printed_book_page_start) if (ch_obj and ch_obj.printed_book_page_start is not None) else 1,
            edition,
            lang,
            ch_num,
            title_std,
        )

    return None, None, None, None, edition, lang, ch_num, title_std


_chapter_gen_locks: dict[str, threading.Lock] = {}
_chapter_gen_locks_guard = threading.Lock()


def _get_chapter_gen_lock(chapter_id: str) -> threading.Lock:
    with _chapter_gen_locks_guard:
        lk = _chapter_gen_locks.get(chapter_id)
        if lk is None:
            lk = threading.Lock()
            _chapter_gen_locks[chapter_id] = lk
        return lk


def ensure_chapter_embeddings_from_pdf(
    subject_id: str,
    chapter_id: str,
    board_id: Optional[str] = "maharashtra_ssc",
    standard: Optional[int] = None,
    generate_if_missing: bool = True,
) -> tuple[ChapterEmbeddingBundle, dict[str, Any]]:
    """
    Strictly ensure embeddings for ONE entire chapter:
    - If approved embeddings ALREADY exist in `vidyaverse_v2_cosine`: LOAD ONLY (zero regeneration).
    - If missing and `generate_if_missing=True`: extract ONLY that chapter's pages from its PDF,
      chunk, upsert into SQLite + FTS5 + ChromaDB `vidyaverse_v2_cosine`, and load into cache.
    Never modifies or deletes any other chapter or collection.
    """
    api_sub = canonical_subject_id_for_api(subject_id)
    exact_ch = (chapter_id or "").strip()
    eff_board = (board_id or "maharashtra_ssc").strip()
    ch_obj = get_chapter(exact_ch)
    if not ch_obj:
        raise ValueError(f"Chapter '{exact_ch}' not found.")
    eff_std = int(standard) if standard is not None else int(getattr(ch_obj, "standard", None) or 4)

    cache = get_chapter_embedding_cache()
    pdf_path, pdf_start, pdf_end, pr_start, edition, lang, ch_num, resolved_std = _resolve_chapter_pdf_and_pages(
        api_sub, exact_ch
    )
    page_range_label = (
        f"{pdf_start}-{pdf_end}" if (pdf_start is not None and pdf_end is not None) else None
    )
    pdf_name = pdf_path.name if pdf_path else None

    # Fast path: embeddings already available -> load only!
    bundle, cache_hit = cache.get_or_load_chapter_embeddings(
        subject_id=api_sub,
        chapter_id=exact_ch,
        board_id=eff_board,
        standard=eff_std,
    )
    if bundle.embedding_count > 0 or not generate_if_missing:
        return bundle, bundle.status_dict(
            cache_hit=cache_hit,
            action="loaded",
            generated_embeddings=0,
            pdf_source=pdf_name,
            page_range=page_range_label,
        )

    # Missing embeddings -> generate strictly for THIS chapter from its PDF (serialized per chapter)
    gen_lock = _get_chapter_gen_lock(exact_ch)
    with gen_lock:
        # Re-check inside lock in case another request just finished generating
        bundle, cache_hit = cache.get_or_load_chapter_embeddings(
            subject_id=api_sub,
            chapter_id=exact_ch,
            board_id=eff_board,
            standard=eff_std,
            force_reload=True,
        )
        if bundle.embedding_count > 0:
            return bundle, bundle.status_dict(
                cache_hit=cache_hit,
                action="loaded",
                generated_embeddings=0,
                pdf_source=pdf_name,
                page_range=page_range_label,
            )

        if not pdf_path or not pdf_path.exists():
            raise FileNotFoundError(f"Source PDF for chapter '{exact_ch}' was not found on the server.")

        import pymupdf

        from backend.services.indexing import embed_passages
        from backend.services.knowledge.ingestion import get_v2_cosine_collection

        marathi_ocr_cache: dict[str, str] = {}
        ocr_used = False
        if api_sub == "marathi":
            ocr_path = settings.std4_textbooks_dir / "ocr_cache" / "marathi_pages.json"
            if ocr_path.exists():
                try:
                    marathi_ocr_cache = json.loads(ocr_path.read_text(encoding="utf-8"))
                except Exception:
                    marathi_ocr_cache = {}

        doc = pymupdf.open(pdf_path)
        try:
            start_idx = max(0, (pdf_start or 1) - 1)
            end_idx = min(len(doc) - 1, (pdf_end - 1) if pdf_end is not None else (len(doc) - 1))
            if end_idx < start_idx:
                raise ValueError(f"Invalid PDF page range for chapter '{exact_ch}'.")

            src_id = f"src_std4_{exact_ch}" if resolved_std == 4 else f"src_{exact_ch}"
            sha = _sha256_file(pdf_path)
            now = datetime.now(timezone.utc).isoformat()
            base_pr = pr_start if pr_start is not None else 1

            chunk_rows: list[tuple] = []
            fts_rows: list[tuple] = []
            page_rows: list[tuple] = []
            vec_ids: list[str] = []
            vec_docs: list[str] = []
            vec_metas: list[dict[str, Any]] = []

            for offset_i, p_idx in enumerate(range(start_idx, end_idx + 1)):
                phys_page = p_idx + 1
                printed_page = str(base_pr + offset_i)
                raw_txt = ""
                if api_sub == "marathi" and str(phys_page) in marathi_ocr_cache:
                    raw_txt = str(marathi_ocr_cache[str(phys_page)] or "")
                    ocr_used = True
                else:
                    raw_txt = doc[p_idx].get_text("text") or ""
                cleaned_page = clean_extracted_text(raw_txt)
                page_rows.append(
                    (f"pm_{src_id}_{phys_page}", src_id, phys_page, printed_page, exact_ch, 0.95 if ocr_used else 1.0)
                )
                for c_idx, frag in enumerate(_chunk_chapter_text(cleaned_page)):
                    chunk_id = (
                        f"std4_{exact_ch}_p{phys_page}_c{c_idx}"
                        if resolved_std == 4
                        else f"chk_{api_sub}_{exact_ch}_p{phys_page}_{c_idx}"
                    )
                    meta = {
                        "chunk_id": chunk_id,
                        "source_id": src_id,
                        "subject_id": api_sub,
                        "chapter_id": exact_ch,
                        "chapter_number": ch_num,
                        "chapter_title": ch_obj.title,
                        "board_id": eff_board,
                        "standard": resolved_std,
                        "edition": edition,
                        "language": lang,
                        "physical_page": phys_page,
                        "printed_page": printed_page,
                        "approval_status": "approved",
                        "source_type": "textbook",
                    }
                    chunk_rows.append(
                        (
                            chunk_id,
                            src_id,
                            api_sub,
                            exact_ch,
                            eff_board,
                            resolved_std,
                            lang,
                            phys_page,
                            printed_page,
                            c_idx,
                            frag,
                            frag,
                            json.dumps(meta, ensure_ascii=False),
                            "e5-small-cosine-v2",
                        )
                    )
                    fts_rows.append((chunk_id, api_sub, exact_ch, frag))
                    vec_ids.append(chunk_id)
                    vec_docs.append(frag)
                    vec_metas.append(meta)
        finally:
            doc.close()

        if not vec_docs:
            raise ValueError(f"No readable text was found in PDF pages {start_idx + 1}-{end_idx + 1} for '{exact_ch}'.")

        # Upsert strictly THIS chapter's source_document, textbook_chunks, FTS5, and page_maps
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO source_documents
                (source_id, subject_id, chapter_id, board_id, standard, source_type, title, file_path, sha256, approval_status, uploaded_by, approved_by, ocr_used, created_at)
                VALUES (?, ?, ?, ?, ?, 'textbook', ?, ?, ?, 'approved', 'system', 'system', ?, ?)
                ON CONFLICT(source_id) DO UPDATE SET
                    title = excluded.title,
                    file_path = excluded.file_path,
                    sha256 = excluded.sha256,
                    approval_status = 'approved',
                    ocr_used = excluded.ocr_used
                """,
                (src_id, api_sub, exact_ch, eff_board, resolved_std, ch_obj.title, str(pdf_path), sha, 1 if ocr_used else 0, now),
            )
            conn.execute("DELETE FROM textbook_chunks WHERE source_id = ?", (src_id,))
            if resolved_std == 4:
                conn.execute("DELETE FROM textbook_chunks_fts WHERE chapter_id = ? AND chunk_id LIKE 'std4_%'", (exact_ch,))
            else:
                conn.execute("DELETE FROM textbook_chunks_fts WHERE chapter_id = ? AND chunk_id LIKE 'chk_%'", (exact_ch,))
            conn.execute("DELETE FROM page_maps WHERE source_id = ?", (src_id,))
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
            conn.executemany(
                "INSERT OR REPLACE INTO page_maps (map_id, source_id, physical_page, printed_page, chapter_id, ocr_confidence) VALUES (?, ?, ?, ?, ?, ?)",
                page_rows,
            )
            conn.commit()

        # Embed & upsert ONLY this chapter's vectors into vidyaverse_v2_cosine
        v2_coll = get_v2_cosine_collection()
        for b_start in range(0, len(vec_docs), 24):
            b_docs = vec_docs[b_start : b_start + 24]
            b_ids = vec_ids[b_start : b_start + 24]
            b_metas = vec_metas[b_start : b_start + 24]
            b_vecs = embed_passages(b_docs)
            v2_coll.upsert(ids=b_ids, embeddings=b_vecs, documents=b_docs, metadatas=b_metas)

        bundle, _ = cache.get_or_load_chapter_embeddings(
            subject_id=api_sub,
            chapter_id=exact_ch,
            board_id=eff_board,
            standard=eff_std,
            force_reload=True,
        )
        return bundle, bundle.status_dict(
            cache_hit=False,
            action="generated",
            generated_embeddings=len(vec_ids),
            pdf_source=pdf_name,
            page_range=f"{start_idx + 1}-{end_idx + 1}",
        )


_chapter_cache: Optional[ChapterEmbeddingCache] = None
_chapter_cache_lock = threading.Lock()


def get_chapter_embedding_cache() -> ChapterEmbeddingCache:
    global _chapter_cache
    if _chapter_cache is None:
        with _chapter_cache_lock:
            if _chapter_cache is None:
                _chapter_cache = ChapterEmbeddingCache()
    return _chapter_cache
