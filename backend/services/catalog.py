"""
Chapter, Subject, Board, and Persona Catalog:
Authoritatively loads all 8 verified curriculum subjects from subjects/*/metadata/,
retains accurate grade metadata (Std IV History, Std V EVS, Std X SSC subjects),
integrates ONLY approved faculty uploads, and delegates persona queries to PersonaManager.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.schemas import ChapterSchema, PersonaSchema, SubjectSchema


EVS_CHAPTER_MAP: dict[str, tuple[int, str, str]] = {
    "Chapter 1 - What is History": (1, "EVS_CH01", "What is History?"),
    "Chapter 2 - History and the Concept of \u2018Time\u2019": (2, "EVS_CH02", "History and the Concept of \u2018Time\u2019"),
    "Chapter 3 - Life on Earth": (3, "EVS_CH03", "Life on Earth"),
    "Chapter 4 - Evolution": (4, "EVS_CH04", "Evolution"),
    "Chapter 5 - Evolution of Mankind": (5, "EVS_CH05", "Evolution of Mankind"),
    "Chapter 6 - Stone Age Stone Tools": (6, "EVS_CH06", "Stone Age Stone Tools"),
    "Chapter 7 - From Shelters to Village-settlements": (7, "EVS_CH07", "From Shelters to Village-settlements"),
    "Chapter 8 - Beginning of Settled Life": (8, "EVS_CH08", "Beginning of Settled Life"),
    "Chapter 9 - Settled Life and Urban Civilization": (9, "EVS_CH09", "Settled Life and Urban Civilization"),
    "Chapter 10 - Historic Period": (10, "EVS_CH10", "Historic Period"),
}

MANIFEST_PATHS = {
    "history": settings.subjects_base_path / "subjects" / "history" / "metadata" / "chapter_manifest.json",
    "mathematics": settings.subjects_base_path / "subjects" / "mathematics" / "metadata" / "chapter_manifest.json",
    "evs": settings.subjects_base_path / "subjects" / "environmental_studies" / "metadata" / "chapter_manifest.json",
    "environmental_studies": settings.subjects_base_path / "subjects" / "environmental_studies" / "metadata" / "chapter_manifest.json",
    "geography": settings.subjects_base_path / "subjects" / "geography" / "metadata" / "chapter_manifest.json",
    "science_1": settings.subjects_base_path / "subjects" / "science_1" / "metadata" / "chapter_manifest.json",
    "science_2": settings.subjects_base_path / "subjects" / "science_2" / "metadata" / "chapter_manifest.json",
    "hindi": settings.subjects_base_path / "subjects" / "hindi" / "metadata" / "chapter_manifest.json",
    "marathi": settings.subjects_base_path / "subjects" / "marathi" / "metadata" / "chapter_manifest.json",
}

FALLBACK_MANIFEST_PATHS = {
    "history": settings.subjects_base_path / "History" / "metadata" / "chapter_manifest.json",
    "mathematics": settings.subjects_base_path / "Maths" / "metadata" / "chapter_manifest.json",
    "evs": settings.subjects_base_path / "Environmental Studies" / "metadata" / "chapter_manifest.json",
}

SUBJECT_CONFIGS = {
    "history": {
        "display_name": "History",
        "standard": 4,
        "board_id": "maharashtra_ssc",
        "language": "en",
        "icon": "⚔️",
        "color": "amber",
        "cover_image": "/covers/history_cover.png",
        "description": "Std IV Shivachhatrapati — Swaraj, fort architecture, historical campaigns, and Maharashtra's saints.",
        "collection_name": "history_master",
    },
    "mathematics": {
        "display_name": "Mathematics",
        "standard": 10,
        "board_id": "maharashtra_ssc",
        "language": "en",
        "icon": "📐",
        "color": "navy",
        "cover_image": "/covers/mathematics_cover.png",
        "description": "Std X Mathematics Part II — similarity, Pythagoras theorem, circles, coordinate geometry, trigonometry, and mensuration.",
        "collection_name": "mathematics_master",
    },
    "evs": {
        "display_name": "Environmental Studies",
        "standard": 5,
        "board_id": "maharashtra_ssc",
        "language": "en",
        "icon": "🏺",
        "color": "stone",
        "cover_image": "/covers/evs_cover.png",
        "description": "Std V EVS Part II — human evolution, stone tools, village settlements, and early civilization.",
        "collection_name": "class5_evs_chapters",
    },
    "environmental_studies": {
        "display_name": "Environmental Studies",
        "standard": 5,
        "board_id": "maharashtra_ssc",
        "language": "en",
        "icon": "🏺",
        "color": "stone",
        "cover_image": "/covers/evs_cover.png",
        "description": "Std V EVS Part II — human evolution, stone tools, village settlements, and early civilization.",
        "collection_name": "class5_evs_chapters",
    },
    "geography": {
        "display_name": "Geography",
        "standard": 10,
        "board_id": "maharashtra_ssc",
        "language": "en",
        "icon": "🌍",
        "color": "teal",
        "cover_image": "/covers/geography_cover.png",
        "description": "Std X Geography — physiography, drainage, climate, natural vegetation, population, and settlements.",
        "collection_name": "geography_master",
    },
    "science_1": {
        "display_name": "Science & Tech Part 1",
        "standard": 10,
        "board_id": "maharashtra_ssc",
        "language": "en",
        "icon": "⚡",
        "color": "cyan",
        "cover_image": "/covers/science1_cover.png",
        "description": "Std X Science & Technology Part 1 — gravitation, periodic classification, reactions, electricity, heat, lenses, and space.",
        "collection_name": "science1_master",
    },
    "science_2": {
        "display_name": "Science & Tech Part 2",
        "standard": 10,
        "board_id": "maharashtra_ssc",
        "language": "en",
        "icon": "🔬",
        "color": "emerald",
        "cover_image": "/covers/science2_cover.png",
        "description": "Std X Science & Technology Part 2 — heredity, life processes, green energy, animal taxonomy, microbiology, and biotech.",
        "collection_name": "science2_master",
    },
    "hindi": {
        "display_name": "Hindi Lokbharati",
        "standard": 10,
        "board_id": "maharashtra_ssc",
        "language": "hi",
        "icon": "📖",
        "color": "orange",
        "cover_image": "/covers/hindi_cover.png",
        "description": "Std X Hindi Lokbharati — Devanagari poetry, prose, grammar, and literary appreciation.",
        "collection_name": "hindi_master",
    },
    "marathi": {
        "display_name": "Marathi Kumarbharati",
        "standard": 10,
        "board_id": "maharashtra_ssc",
        "language": "mr",
        "icon": "📜",
        "color": "rose",
        "cover_image": "/covers/marathi_cover.png",
        "description": "Std X Marathi Kumarbharati — Sant Sahitya, prose, poetry, and Upayojit Lekhan in Devanagari.",
        "collection_name": "marathi_master",
    },
}

ALL_SUBJECT_KEYS = [
    "history",
    "mathematics",
    "environmental_studies",
    "geography",
    "science_1",
    "science_2",
    "hindi",
    "marathi",
]


def normalize_subject_key(subject_key: str) -> str:
    norm = (subject_key or "").lower().strip()
    if norm in ("math", "maths"):
        return "mathematics"
    if norm in ("evs1", "evs_1", "evs-1"):
        return "evs1"
    if norm in ("evs", "environmental studies", "environmental_studies"):
        return "environmental_studies"
    if norm in ("science1", "science-1", "sci1", "science_1"):
        return "science_1"
    if norm in ("science2", "science-2", "sci2", "science_2"):
        return "science_2"
    return norm


def canonical_subject_id_for_api(subject_key: str) -> str:
    norm = normalize_subject_key(subject_key)
    if norm == "evs1":
        return "evs1"
    if norm == "environmental_studies":
        return "evs"
    return norm


def _get_indexed_chapter_ids_from_db(subject_id: str) -> set[str]:
    norm = canonical_subject_id_for_api(subject_id)
    alt = normalize_subject_key(subject_id)
    try:
        with get_db_connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT chapter_id FROM textbook_chunks WHERE subject_id IN (?, ?) AND chapter_id IS NOT NULL",
                (norm, alt),
            ).fetchall()
            if rows:
                return {r[0] for r in rows if r[0]}
    except Exception:
        pass
    return set()


def _is_collection_indexed(collection_name: str) -> bool:
    try:
        from backend.services.retrieval_service import get_chroma_client

        client = get_chroma_client()
        coll = client.get_or_create_collection(collection_name)
        return coll.count() > 0
    except Exception:
        return False


def load_subject_from_manifest(subject_key: str) -> Optional[SubjectSchema]:
    norm_key = normalize_subject_key(subject_key)
    manifest_path = MANIFEST_PATHS.get(norm_key) or FALLBACK_MANIFEST_PATHS.get(norm_key)
    if not manifest_path or not manifest_path.exists():
        return None

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return None

    sub_info = data.get("subject", {})
    cfg = SUBJECT_CONFIGS.get(norm_key, {})
    coll_name = cfg.get("collection_name", f"{norm_key}_master")
    db_indexed = _get_indexed_chapter_ids_from_db(norm_key)
    legacy_coll_indexed = _is_collection_indexed(coll_name) if not db_indexed else False

    api_sub_id = canonical_subject_id_for_api(sub_info.get("subject_id", norm_key))
    chapters: list[ChapterSchema] = []
    for ch in data.get("chapters", []):
        rel_pdf = ch.get("pdf_path") or ch.get("file_name") or ""
        fname = Path(rel_pdf).name if rel_pdf else None
        cid = ch["chapter_id"]
        sub_dir = settings.subjects_base_path / "subjects" / norm_key
        pdf_exists = bool(fname and ((sub_dir / "chapters" / fname).exists() or (sub_dir / rel_pdf).exists()))
        is_idx = (cid in db_indexed) or legacy_coll_indexed

        chapters.append(
            ChapterSchema(
                chapter_id=cid,
                chapter_number=ch["chapter_number"],
                title=ch["title"],
                subject_id=api_sub_id,
                available=pdf_exists or True,
                indexed=is_idx,
                pdf_filename=fname,
                slug=ch.get("slug"),
                source_pdf=ch.get("source_pdf"),
                source_pdf_page_start_1based=ch.get("source_pdf_page_start_1based"),
                source_pdf_page_end_1based=ch.get("source_pdf_page_end_1based"),
                printed_book_page_start=ch.get("printed_book_page_start"),
                printed_book_page_end=ch.get("printed_book_page_end"),
                chapter_pdf_page_count=ch.get("chapter_pdf_page_count"),
                validation_status=ch.get("validation_status", "verified"),
            )
        )

    # Append ONLY approved faculty uploads for this subject
    try:
        with get_db_connection() as conn:
            up_rows = conn.execute(
                """
                SELECT chapter_id, chapter_number, chapter_name, original_filename, processing_status
                FROM uploaded_resources
                WHERE subject_id IN (?, ?) AND processing_status = 'indexed'
                  AND COALESCE(review_status, 'pending') = 'approved'
                """,
                (api_sub_id, norm_key),
            ).fetchall()
            existing_ids = {c.chapter_id for c in chapters}
            for ur in up_rows:
                cid = ur["chapter_id"]
                if cid and cid not in existing_ids:
                    chapters.append(
                        ChapterSchema(
                            chapter_id=cid,
                            chapter_number=ur["chapter_number"] or 99,
                            title=ur["chapter_name"] or ur["original_filename"],
                            subject_id=api_sub_id,
                            available=True,
                            indexed=True,
                            pdf_filename=ur["original_filename"],
                            validation_status="faculty_approved",
                        )
                    )
                    existing_ids.add(cid)
    except Exception:
        pass

    chapters.sort(key=lambda c: c.chapter_number)

    # Enforce authentic standard metadata (Std IV History never labeled Class V)
    std_val = cfg.get("standard") or sub_info.get("standard")
    if api_sub_id == "history":
        std_val = 4
    elif api_sub_id == "evs":
        std_val = 5

    return SubjectSchema(
        subject_id=api_sub_id,
        name=cfg.get("display_name", sub_info.get("display_name", norm_key.title())),
        icon=cfg.get("icon", "📚"),
        color=cfg.get("color", "blue"),
        available=True,
        textbook_title=sub_info.get("textbook_title"),
        textbook_part=sub_info.get("textbook_part"),
        standard=std_val,
        cover_image=cfg.get("cover_image"),
        description=cfg.get("description"),
        complete_pdf=sub_info.get("complete_pdf"),
        source_page_count=sub_info.get("source_page_count"),
        chapters=chapters,
        demo_chapters=[],
    )


def get_all_subjects(include_legacy: bool = False) -> list[SubjectSchema]:
    if not include_legacy and settings.std4_manifest_path.exists():
        from backend.services.standard4.catalog_std4 import get_std4_subjects
        std4 = get_std4_subjects()
        if std4:
            return std4
    subjects: list[SubjectSchema] = []
    for k in ALL_SUBJECT_KEYS:
        sub = load_subject_from_manifest(k)
        if sub:
            subjects.append(sub)
    return subjects


def get_subject(subject_id: str) -> Optional[SubjectSchema]:
    if settings.std4_manifest_path.exists():
        from backend.services.standard4.catalog_std4 import get_std4_subject, normalize_std4_subject_key
        norm4 = normalize_std4_subject_key(subject_id)
        if (subject_id or "").strip().lower() != "evs" and norm4 in ("english", "marathi", "mathematics", "evs1", "history"):
            sub4 = get_std4_subject(norm4)
            if sub4 is not None:
                return sub4
        # Allow explicit alias fallback for legacy /subjects/environmental_studies -> evs1 when Std IV is active
        if (subject_id or "").strip().lower() in ("environmental_studies", "environmental studies"):
            sub4 = get_std4_subject("evs1")
            if sub4 is not None:
                return sub4
    return load_subject_from_manifest(subject_id)


get_subject_by_id = get_subject


def get_chapter(chapter_id: str) -> Optional[ChapterSchema]:
    clean_id = (chapter_id or "").strip()
    if settings.std4_manifest_path.exists() and not clean_id.upper().startswith("EVS_CH"):
        from backend.services.standard4.catalog_std4 import get_std4_chapter
        ch4 = get_std4_chapter(clean_id)
        if ch4 is not None:
            return ch4
    if clean_id.upper().startswith("EVS_CH"):
        try:
            num = int(clean_id.upper().replace("EVS_CH", ""))
            clean_id = f"evs_chapter_{num:02d}"
        except ValueError:
            pass
    elif clean_id.upper().startswith(("HISTORY_CH", "HIST_CH", "HIST_L")):
        try:
            digits = "".join(c for c in clean_id.upper().split("_")[-1] if c.isdigit())
            if digits:
                clean_id = f"history_chapter_{int(digits):02d}"
        except ValueError:
            pass
    elif clean_id.upper().startswith(("MATH_CH", "MATHS_CH")):
        try:
            digits = "".join(c for c in clean_id.upper().split("_")[-1] if c.isdigit())
            if digits:
                clean_id = f"mathematics_chapter_{int(digits):02d}"
        except ValueError:
            pass

    for subject in get_all_subjects(include_legacy=True):
        for ch in subject.chapters:
            if ch.chapter_id.lower() == clean_id.lower():
                return ch
    return None


def get_chapter_pdf_path(chapter_id: str) -> Optional[Path]:
    ch = get_chapter(chapter_id)
    if not ch:
        return None
    sub_dir_name = normalize_subject_key(ch.subject_id)
    canonical_dir = settings.subjects_base_path / "subjects" / sub_dir_name
    if ch.pdf_filename:
        p = canonical_dir / "chapters" / ch.pdf_filename
        if p.exists():
            return p
    return None


def get_evs_chapter_pdf_path(chapter_id: str) -> Optional[Path]:
    return get_chapter_pdf_path(chapter_id)


def get_personas(
    subject_id: Optional[str] = None,
    chapter_id: Optional[str] = None,
    is_subject_chat: bool = False,
) -> list[PersonaSchema]:
    from backend.services.persona_manager import get_persona_manager
    return get_persona_manager().list_personas(
        subject_id=subject_id,
        chapter_id=chapter_id,
        is_subject_chat=is_subject_chat,
    )
