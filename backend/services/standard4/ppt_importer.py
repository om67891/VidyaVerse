"""
Import teacher-supplied PowerPoint (.pptx) decks into Standard IV chapter_decks
and derive matching slide-grounded 10-MCQ chapter_quizzes.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pptx import Presentation

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.services.standard4.quiz_lock_service import get_or_create_chapter_quiz


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_pptx_slides(pptx_path: Path, subject_id: str, chapter_id: str) -> list[dict[str, Any]]:
    prs = Presentation(str(pptx_path))
    assets_dir = settings.project_root / "frontend" / "public" / "slides" / "std4" / chapter_id
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Clear previously extracted assets for this chapter so re-imports stay clean
    for old_f in assets_dir.glob("*"):
        if old_f.is_file():
            old_f.unlink()

    slides_out: list[dict[str, Any]] = []
    for idx, slide in enumerate(prs.slides, 1):
        # Extract meaningful illustrations (skip tiny <= 5KB decorative UI icons)
        img_urls: list[str] = []
        img_idx = 0
        for shape in slide.shapes:
            if shape.shape_type == 13:  # PICTURE
                blob = shape.image.blob
                if len(blob) <= 5000:
                    continue
                img_idx += 1
                ext = (shape.image.ext or "png").lower()
                fname = f"slide_{idx:02d}_img_{img_idx:02d}.{ext}"
                (assets_dir / fname).write_bytes(blob)
                img_urls.append(f"/slides/std4/{chapter_id}/{fname}")

        # Collect non-watermark text blocks sorted top-to-bottom, left-to-right
        text_shapes: list[tuple[int, int, str]] = []
        for shape in slide.shapes:
            if not getattr(shape, "has_text_frame", False):
                continue
            lines = [p.text.strip() for p in shape.text_frame.paragraphs if p.text and p.text.strip()]
            joined = "\n".join(lines).strip()
            if not joined or "made with gamma" in joined.lower():
                continue
            top = int(getattr(shape, "top", 0) or 0)
            left = int(getattr(shape, "left", 0) or 0)
            text_shapes.append((top, left, joined))

        text_shapes.sort(key=lambda item: (item[0], item[1]))
        texts = [t[2] for t in text_shapes]

        kicker = ""
        title = f"Slide {idx}"
        body_parts: list[str] = []
        interaction_prompt = ""

        if texts:
            # First short uppercase/kicker pill if present
            if len(texts) >= 2 and len(texts[0]) <= 40 and texts[0].upper() == texts[0]:
                kicker = texts[0]
                title = texts[1].replace("\n", " — ")
                rest = texts[2:]
            else:
                title = texts[0].replace("\n", " — ")
                rest = texts[1:]

            for block in rest:
                low = block.lower()
                if "imagine " in low or ("?" in block and idx in (5, 8)):
                    interaction_prompt = block
                else:
                    body_parts.append(block)

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes and notes not in body_parts:
                body_parts.append(notes)

        body_text = "\n\n".join(body_parts).strip() or title
        if not interaction_prompt and idx == 10:
            interaction_prompt = "Discuss these review questions and sing a powada with your class!"

        # Determine source page numbers referenced on the slide or default chapter pages (1-2 for History Ch 1)
        pg_matches = re.findall(r"page\s*(\d+)", f"{body_text} {' '.join(texts)}", flags=re.I)
        source_pages = sorted({int(p) for p in pg_matches}) if pg_matches else ([1] if idx <= 5 else [2])

        role_map = {
            1: "opening_hook",
            2: "main_idea",
            3: "scene_1",
            4: "scene_2",
            5: "scene_3",
            6: "scene_4",
            7: "scene_5",
            8: "prediction_activity",
            9: "daily_life",
            10: "recap",
        }
        slides_out.append(
            {
                "slide_id": f"slide_{idx:02d}",
                "slide_number": idx,
                "role": role_map.get(idx, f"scene_{idx}"),
                "title": title[:160],
                "body": body_text,
                "interaction_prompt": interaction_prompt or (f"Kicker: {kicker}" if kicker and idx == 1 else ""),
                "visual_hint": kicker or f"Slide {idx} visual from {pptx_path.name}",
                "visual_payload": {
                    "type": "ppt_slide",
                    "kicker": kicker,
                    "images": img_urls,
                    "ppt_filename": pptx_path.name,
                    "caption": kicker or title,
                },
                "source_pages": source_pages,
                "language": "mr" if subject_id == "marathi" else "en",
            }
        )

    return slides_out


def import_ppt_for_chapter(
    pptx_path: Path,
    subject_id: str,
    chapter_id: str,
) -> dict[str, Any]:
    if not pptx_path.exists():
        raise FileNotFoundError(f"PPTX not found: {pptx_path}")

    slides = _parse_pptx_slides(pptx_path, subject_id, chapter_id)
    if len(slides) != 10:
        raise ValueError(f"Expected 10 slides in {pptx_path.name}, found {len(slides)}.")

    all_pages = sorted({pg for s in slides for pg in (s.get("source_pages") or [1])})
    now = _utcnow()

    with get_db_connection() as conn:
        existing = conn.execute(
            "SELECT deck_id, version FROM chapter_decks WHERE subject_id = ? AND chapter_id = ? ORDER BY version DESC LIMIT 1",
            (subject_id, chapter_id),
        ).fetchone()

        if existing:
            deck_id = existing["deck_id"]
            ver = int(existing["version"])
            conn.execute(
                """
                UPDATE chapter_decks
                SET source_pages_json = ?, slides_json = ?, source_url = ?, edition = 'ppt_upload', status = 'published'
                WHERE deck_id = ?
                """,
                (json.dumps(all_pages), json.dumps(slides, ensure_ascii=False), f"ppt:{pptx_path.name}", deck_id),
            )
        else:
            deck_id = f"deck_{subject_id}_{chapter_id}_v1"
            ver = 1
            conn.execute(
                """
                INSERT INTO chapter_decks
                (deck_id, subject_id, chapter_id, standard, version, status, title, language, source_url, edition, source_pages_json, slides_json, created_at)
                VALUES (?, ?, ?, 4, 1, 'published', ?, 'en', ?, 'ppt_upload', ?, ?, ?)
                """,
                (deck_id, subject_id, chapter_id, slides[0]["title"], f"ppt:{pptx_path.name}", json.dumps(all_pages), json.dumps(slides, ensure_ascii=False), now),
            )

        # Regenerate this chapter's quiz strictly from the newly imported PPT slides
        conn.execute(
            "DELETE FROM chapter_quizzes WHERE subject_id = ? AND chapter_id = ? AND deck_version = ?",
            (subject_id, chapter_id, ver),
        )
        conn.commit()

    quiz = get_or_create_chapter_quiz(subject_id, chapter_id, deck_version=ver)
    return {
        "deck_id": deck_id,
        "subject_id": subject_id,
        "chapter_id": chapter_id,
        "version": ver,
        "slides_count": len(slides),
        "images_extracted": sum(len(s["visual_payload"]["images"]) for s in slides),
        "quiz_id": quiz["quiz_id"],
        "quiz_questions": len(quiz["questions"]),
    }


def main() -> None:
    default_ppt = settings.project_root / "PPT" / "4th" / "History" / "Chapter_1" / "Maharashtra-before-Shivaji.pptx"
    res = import_ppt_for_chapter(default_ppt, "history", "history_chapter_01")
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
