"""Standard IV Catalog & Manifest Loader with real readiness metrics and strict alias/chapter resolution."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.schemas import ChapterSchema, SubjectSchema
from backend.services.standard4.importer import STD4_BOOKS

STD4_SUBJECT_ORDER: tuple[str, ...] = ("english", "marathi", "mathematics", "evs1", "history")

_STD4_BOOK_MAP: dict[str, dict[str, Any]] = {b["subject_key"]: b for b in STD4_BOOKS}


def normalize_std4_subject_key(raw: str) -> str:
    s = (raw or "").strip().lower()
    if s in ("math", "maths", "mathematics"):
        return "mathematics"
    if s in ("evs1", "evs_1", "evs-1", "evs", "environmental_studies", "environmental studies"):
        return "evs1"
    if s in ("history", "evs2", "evs_2", "evs-2"):
        return "history"
    if s in ("english", "eng"):
        return "english"
    if s in ("marathi", "mr"):
        return "marathi"
    return s


def _load_manifest_dict() -> Optional[dict[str, Any]]:
    p = settings.std4_manifest_path
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _get_indexed_chapters_std4(subject_key: str) -> set[str]:
    try:
        with get_db_connection() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT tc.chapter_id
                FROM textbook_chunks tc
                JOIN source_documents sd ON sd.source_id = tc.source_id
                WHERE tc.subject_id = ? AND tc.standard = 4 AND sd.approval_status = 'approved'
                  AND tc.chapter_id IS NOT NULL
                """,
                (subject_key,),
            ).fetchall()
            return {r[0] for r in rows if r[0]}
    except Exception:
        return set()


def _get_deck_published_chapters_std4(subject_key: str) -> set[str]:
    try:
        with get_db_connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT chapter_id FROM chapter_decks WHERE subject_id = ? AND status = 'published'",
                (subject_key,),
            ).fetchall()
            return {r[0] for r in rows if r[0]}
    except Exception:
        return set()


def get_std4_subject(subject_id: str) -> Optional[SubjectSchema]:
    sub_key = normalize_std4_subject_key(subject_id)
    if sub_key not in _STD4_BOOK_MAP:
        return None

    manifest = _load_manifest_dict()
    m_subj = None
    if manifest:
        m_subj = next((s for s in manifest.get("subjects", []) if s.get("subject_key") == sub_key), None)

    book_def = _STD4_BOOK_MAP[sub_key]
    indexed_set = _get_indexed_chapters_std4(sub_key)
    chapters: list[ChapterSchema] = []

    if m_subj:
        for ch in m_subj.get("chapters", []):
            cid = ch["chapter_id"]
            chapters.append(
                ChapterSchema(
                    chapter_id=cid,
                    chapter_number=int(ch["chapter_number"]),
                    title=ch["title"],
                    subject_id=sub_key,
                    available=bool(ch.get("coverage_verified", True)),
                    indexed=(cid in indexed_set),
                    pdf_filename=ch.get("source_pdf"),
                    slug=re.sub(r"[^a-z0-9]+", "_", ch["title"].lower()).strip("_"),
                    source_pdf=ch.get("source_pdf"),
                    source_pdf_page_start_1based=ch.get("source_pdf_page_start_1based"),
                    source_pdf_page_end_1based=ch.get("source_pdf_page_end_1based"),
                    printed_book_page_start=ch.get("printed_book_page_start"),
                    printed_book_page_end=ch.get("printed_book_page_end"),
                    chapter_pdf_page_count=ch.get("chapter_pdf_page_count"),
                    validation_status=ch.get("validation_status", "verified"),
                )
            )
    else:
        # Derive only if PDF verified on disk, never mark missing books ready
        pdf_exists = (settings.std4_textbooks_dir / f"{sub_key}.pdf").exists()
        if not pdf_exists:
            return SubjectSchema(
                subject_id=sub_key,
                name=book_def["display_name"],
                icon=book_def["icon"],
                color=book_def["color"],
                available=False,
                textbook_title=book_def["textbook_title"],
                textbook_part=book_def["textbook_part"],
                standard=4,
                cover_image=book_def["cover_image"],
                description=book_def["description"],
                complete_pdf=f"{sub_key}.pdf",
                source_page_count=0,
                chapters=[],
                demo_chapters=[],
            )
        offset = int(book_def["page_offset"])
        for chap_num, title, pr_start, pr_end in book_def["chapters"]:
            cid = f"{sub_key}_chapter_{chap_num:02d}"
            chapters.append(
                ChapterSchema(
                    chapter_id=cid,
                    chapter_number=chap_num,
                    title=title,
                    subject_id=sub_key,
                    available=True,
                    indexed=(cid in indexed_set),
                    pdf_filename=f"{sub_key}.pdf",
                    source_pdf=f"{sub_key}.pdf",
                    source_pdf_page_start_1based=pr_start + offset,
                    source_pdf_page_end_1based=pr_end + offset,
                    printed_book_page_start=pr_start,
                    printed_book_page_end=pr_end,
                    chapter_pdf_page_count=pr_end - pr_start + 1,
                    validation_status="verified",
                )
            )

    # Also include approved faculty uploads for Standard IV of this subject
    try:
        with get_db_connection() as conn:
            up_rows = conn.execute(
                """
                SELECT chapter_id, chapter_number, chapter_name, original_filename
                FROM uploaded_resources
                WHERE subject_id = ? AND class_number = 4
                  AND processing_status = 'indexed' AND COALESCE(review_status, 'pending') = 'approved'
                """,
                (sub_key,),
            ).fetchall()
            seen_ids = {c.chapter_id for c in chapters}
            for ur in up_rows:
                cid = ur["chapter_id"]
                if cid and cid not in seen_ids:
                    chapters.append(
                        ChapterSchema(
                            chapter_id=cid,
                            chapter_number=ur["chapter_number"] or 99,
                            title=ur["chapter_name"] or ur["original_filename"],
                            subject_id=sub_key,
                            available=True,
                            indexed=True,
                            pdf_filename=ur["original_filename"],
                            validation_status="faculty_approved",
                        )
                    )
                    seen_ids.add(cid)
    except Exception:
        pass

    chapters.sort(key=lambda c: c.chapter_number)
    src_obj = m_subj or book_def
    cover_img = src_obj.get("cover_image") or f"/covers/std4_{sub_key}.png"

    return SubjectSchema(
        subject_id=sub_key,
        name=book_def["display_name"],
        icon=book_def["icon"],
        color=book_def["color"],
        available=len(chapters) > 0,
        textbook_title=src_obj.get("textbook_title"),
        textbook_part=src_obj.get("textbook_part"),
        standard=4,
        cover_image=cover_img,
        description=book_def["description"],
        complete_pdf=src_obj.get("complete_pdf"),
        source_page_count=src_obj.get("source_page_count"),
        chapters=chapters,
        demo_chapters=[],
    )


def get_std4_subjects() -> list[SubjectSchema]:
    out: list[SubjectSchema] = []
    for k in STD4_SUBJECT_ORDER:
        sub = get_std4_subject(k)
        if sub is not None:
            out.append(sub)
    return out


def resolve_std4_chapter_id(raw_chapter_id: str, subject_hint: Optional[str] = None) -> Optional[tuple[str, str]]:
    """
    Resolve padded/unpadded chapter IDs like `history_chapter_1` -> (`history`, `history_chapter_01`),
    `english_chapter_40` -> (`english`, `english_chapter_40`), `evs_chapter_1` -> (`evs1`, `evs1_chapter_01`).
    If subject_hint is provided and mismatches, returns None.
    """
    raw = (raw_chapter_id or "").strip().lower()
    if not raw:
        return None
    norm_hint = normalize_std4_subject_key(subject_hint) if subject_hint else None

    m = re.match(r"^([a-z0-9_]+?)_chapter_0*(\d+)$", raw)
    if m:
        sub_part = normalize_std4_subject_key(m.group(1))
        num = int(m.group(2))
        if norm_hint and sub_part != norm_hint:
            return None
        if sub_part in _STD4_BOOK_MAP:
            return sub_part, f"{sub_part}_chapter_{num:02d}"

    # Legacy history / evs aliases
    if raw.startswith(("hist_ch", "hist_l", "history_ch")):
        digits = "".join(c for c in raw.split("_")[-1] if c.isdigit())
        if digits and (not norm_hint or norm_hint == "history"):
            return "history", f"history_chapter_{int(digits):02d}"
    if raw.startswith("evs_ch") and (not norm_hint or norm_hint == "evs1"):
        digits = "".join(c for c in raw.replace("evs_ch", "") if c.isdigit())
        if digits:
            return "evs1", f"evs1_chapter_{int(digits):02d}"

    return None


def get_std4_chapter(chapter_id: str, subject_id: Optional[str] = None) -> Optional[ChapterSchema]:
    resolved = resolve_std4_chapter_id(chapter_id, subject_hint=subject_id)
    sub_search = [resolved[0]] if resolved else ([normalize_std4_subject_key(subject_id)] if subject_id else list(STD4_SUBJECT_ORDER))
    target_cid = resolved[1] if resolved else (chapter_id or "").strip().lower()

    for sub_key in sub_search:
        subj = get_std4_subject(sub_key)
        if not subj:
            continue
        for ch in subj.chapters:
            if ch.chapter_id.lower() == target_cid:
                return ch
    return None
