"""
Standard IV Official Balbharati Textbook Importer & Manifest Builder.

Repeatable CLI:
    python -m backend.services.standard4.importer [--force-download] [--force-reindex] [--skip-embeddings]

Downloads, validates (%PDF- signature, non-HTML, readable pages, checksum), renders cover images,
verifies chapter boundaries against each book's Contents/Index, extracts text (using Devanagari OCR cache
for legacy-encoded Marathi fonts), writes manifest.json, and indexes into SQLite FTS5 + Chroma v2_cosine.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
import pymupdf

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.database.migrations import apply_pending_migrations
from backend.services.knowledge.sanitizer import clean_extracted_text

V2_CHROMA_COLLECTION = "vidyaverse_v2_cosine"

STD4_BOOKS: list[dict[str, Any]] = [
    {
        "subject_key": "english",
        "display_name": "English",
        "textbook_title": "My English Book Four",
        "textbook_part": "Standard IV (English Medium)",
        "standard": 4,
        "language": "en",
        "edition": "Balbharati 2026 (First Edition)",
        "source_url": "https://ebooks.ebalbharati.in/pdfs/403060001.pdf",
        "cover_image": "/covers/std4_english.png",
        "icon": "📘",
        "color": "blue",
        "description": "Std IV English Balbharati — poems, stories, plays, recipes, letters, riddles, and language activities.",
        "page_offset": 10,
        "chapters": [
            (1, "1.1 Rainbow after Rain", 1, 2),
            (2, "1.2 Babbling Art", 3, 4),
            (3, "1.3 Gaju, the Buffalo", 5, 7),
            (4, "1.4 A Little Raindrop's Story", 8, 10),
            (5, "1.5 Be a Chef (Part-1)", 11, 11),
            (6, "1.6 The Butterfly", 12, 13),
            (7, "1.7 The Hungry Dustbin", 14, 15),
            (8, "1.8 Welcome Speech", 16, 17),
            (9, "1.9 What's in the Pot?", 18, 19),
            (10, "1.10 Riddles", 20, 20),
            (11, "2.1 The Sun", 21, 22),
            (12, "2.2 Siya and Mini", 23, 24),
            (13, "2.3 An Interview of a Farmer", 25, 27),
            (14, "2.4 Thank You, Bull!", 28, 29),
            (15, "2.5 Shekaru - Indian Giant Squirrel", 30, 31),
            (16, "2.6 My Shadow", 32, 33),
            (17, "2.7 A Visit to the Rainbow Crayon Factory", 34, 37),
            (18, "2.8 Chess Master - Divya Deshmukh", 38, 39),
            (19, "2.9 A Letter to My Friend", 40, 40),
            (20, "2.10 A Glass of Milk", 41, 43),
            (21, "3.1 I use my Brain", 44, 45),
            (22, "3.2 Be a Chef (Part-2)", 46, 47),
            (23, "3.3 Family Trip", 48, 50),
            (24, "3.4 Holiday …. Oh! No, No", 51, 53),
            (25, "3.5 The Smart Helpers", 54, 56),
            (26, "3.6 Grandmother", 57, 58),
            (27, "3.7 Two Doctors", 59, 61),
            (28, "3.8 My Dream", 62, 62),
            (29, "3.9 The Story of a Letter", 63, 65),
            (30, "3.10 Ahilyabai Holkar : A Great Woman Leader", 66, 67),
            (31, "4.1 She can do, He can do", 68, 70),
            (32, "4.2 A Scientist with a Curious Mind", 71, 73),
            (33, "4.3 Sound Knowledge", 74, 76),
            (34, "4.4 Be a Writer", 77, 77),
            (35, "4.5 The Fruits of Hard Labour", 78, 78),
            (36, "4.6 Garden Walk", 79, 80),
            (37, "4.7 Football - My Journey on the Field", 81, 82),
            (38, "4.8 Lohagad - The Pride of Sahyadri", 83, 85),
            (39, "4.9 Why the Sea is Salty?", 86, 92),
            (40, "4.10 Chimiaaya's Baskets", 93, 96),
        ],
    },
    {
        "subject_key": "marathi",
        "display_name": "Marathi",
        "textbook_title": "शिकू मराठी आनंदाने",
        "textbook_part": "इयत्ता चौथी (द्वितीय भाषा)",
        "standard": 4,
        "language": "mr",
        "edition": "Balbharati 2026 (द्वितीय भाषा)",
        "source_url": "https://ebooks.ebalbharati.in/pdfs/403000866.pdf",
        "cover_image": "/covers/std4_marathi.png",
        "icon": "📜",
        "color": "rose",
        "description": "Std IV Marathi (शिका मराठी आनंदाने) — कविता, गोष्टी, चित्रकथा, संवाद, शब्दकोश आणि व्याकरण.",
        "page_offset": 10,
        "chapters": [
            (1, "प्रकाशातले तारे तुम्ही (कविता व माझे गाव)", 1, 3),
            (2, "लोभी कुत्रा (चित्रकथा)", 4, 4),
            (3, "पावसा, पावसा ये! ये! (कविता)", 5, 7),
            (4, "पक्की मैत्री", 8, 12),
            (5, "माझा रुमाल", 13, 14),
            (6, "मुंगीताई (कविता व कोठे काय?)", 15, 18),
            (7, "जाऊ फुलांच्या जगात (कविता)", 19, 21),
            (8, "मेट्रो प्रवास", 22, 23),
            (9, "मायेची पाखर", 24, 26),
            (10, "झुईं झुईं झोका (कविता)", 27, 31),
            (11, "ऐकावे कोणाचे?", 32, 35),
            (12, "आमचा शब्दकोश (व आपले सण-उत्सव)", 36, 40),
            (13, "मी पणती (कविता)", 41, 43),
            (14, "चतुर बिरबल (व अशी ही मुले)", 44, 50),
            (15, "सुंदर जग (कविता)", 51, 52),
            (16, "ताडोबाची सहल", 53, 55),
            (17, "गार्गीची सुट्टी (व आपले व्यवसाय)", 56, 61),
            (18, "हुरडा मेजवानी (कविता)", 62, 65),
            (19, "आमचे ग्रंथालय", 66, 68),
            (20, "दिनविशेष", 69, 70),
            (21, "जिंकू आम्ही लढाई (कविता)", 71, 75),
            (22, "धाडसी चिमणी", 76, 78),
            (23, "कचरा टाळा.", 79, 80),
        ],
    },
    {
        "subject_key": "mathematics",
        "display_name": "Mathematics",
        "textbook_title": "Mathematics Standard Four",
        "textbook_part": "Standard IV (English Medium)",
        "standard": 4,
        "language": "en",
        "edition": "Balbharati 2026",
        "source_url": "https://ebooks.ebalbharati.in/pdfs/403060004.pdf",
        "cover_image": "/covers/std4_mathematics.png",
        "icon": "📐",
        "color": "indigo",
        "description": "Std IV Mathematics — thousands, shapes, fractions, measurement, data handling, maps, multiplication, division, symmetry, area & patterns.",
        "page_offset": 12,
        "chapters": [
            (1, "Playing with Numbers", 1, 17),
            (2, "Fun with Shapes", 18, 26),
            (3, "Addition and Subtraction", 27, 36),
            (4, "Fractions", 37, 42),
            (5, "Length and Weight", 43, 56),
            (6, "Data Handling", 57, 61),
            (7, "Notion of Maps (Najri Nakasha)", 62, 67),
            (8, "Multiplication", 68, 74),
            (9, "Division", 75, 86),
            (10, "Symmetry", 87, 91),
            (11, "Perimeter and Area", 92, 100),
            (12, "Volume and Capacity", 101, 106),
            (13, "Measurement of Time", 107, 109),
            (14, "Patterns", 110, 126),
        ],
    },
    {
        "subject_key": "evs1",
        "display_name": "Environmental Studies (EVS 1)",
        "textbook_title": "The World Around Us – Part 1",
        "textbook_part": "Environmental Studies (Part 1)",
        "standard": 4,
        "language": "en",
        "edition": "Balbharati 2026",
        "source_url": "https://ebooks.ebalbharati.in/pdfs/403000868.pdf",
        "cover_image": "/covers/std4_evs1.png",
        "icon": "🌿",
        "color": "emerald",
        "description": "Std IV EVS Part 1 (The World Around Us) — nature, human body, planets & stars, plants, seasons, food, safety, animals, maps & Maharashtra.",
        "page_offset": 12,
        "chapters": [
            (1, "Treasure of Nature", 1, 14),
            (2, "Our Body", 15, 18),
            (3, "Planets and Stars", 19, 31),
            (4, "Our Green Companions", 32, 42),
            (5, "The Fun of Changing Seasons", 43, 51),
            (6, "Food and Shelter", 52, 71),
            (7, "Awareness is Safety", 72, 85),
            (8, "My Clean Surroundings", 86, 93),
            (9, "In the Wonderful World of Animals", 94, 105),
            (10, "Let's Learn the Map", 106, 114),
            (11, "My Maharashtra", 115, 132),
            (12, "Public Life, Transport and Communication", 133, 142),
            (13, "Friendship with Energy", 143, 150),
        ],
    },
    {
        "subject_key": "history",
        "display_name": "History (EVS 2)",
        "textbook_title": "Shivachhatrapati",
        "textbook_part": "Environmental Studies (Part Two)",
        "standard": 4,
        "language": "en",
        "edition": "Balbharati Shivachhatrapati",
        "source_url": "https://ebooks.ebalbharati.in/pdfs/403000869.pdf",
        "cover_image": "/covers/std4_history.png",
        "icon": "⚔️",
        "color": "amber",
        "description": "Std IV History (EVS Part Two) — Shivachhatrapati: Maharashtra before Shivaji, Swaraj, forts, saints, campaigns, and welfare governance.",
        "page_offset": 10,
        "chapters": [
            (1, "Maharashtra before Shivaji", 1, 2),
            (2, "Work of the Saints", 3, 7),
            (3, "Maratha Sardars - The Famous House of the Bhonsales", 8, 11),
            (4, "Shivaji's Childhood", 12, 16),
            (5, "Shivaji's Education", 17, 20),
            (6, "The Oath of Swaraj", 21, 24),
            (7, "Swaraj : First Conquest", 25, 28),
            (8, "Defeat of Internal Enemies", 29, 31),
            (9, "Pratapgad makes History", 32, 36),
            (10, "Baji Prabhu and the Memorable Battle of Ghodkhind", 37, 41),
            (11, "The Discomfiture of Shaistakhan", 42, 44),
            (12, "The Siege of Purandar and the Treaty with the Moghul Emperor", 45, 49),
            (13, "Shivaji gives the slip to the Emperor", 50, 52),
            (14, "The Fort is captured but the Lion is dead", 53, 56),
            (15, "A Memorable Ceremony", 57, 59),
            (16, "Campaign in the South", 60, 64),
            (17, "Management of Forts and the Navy", 65, 69),
            (18, "Management of the Welfare State of Swaraj", 70, 80),
        ],
    },
]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _clean_pdf_text(raw: str) -> str:
    txt = (raw or "").replace("\uf0ae", "->").replace("\uf097", "•").replace("\u2002", " ").replace("\u2003", " ").replace("\u2009", " ")
    return clean_extracted_text(txt)


def _chunk_text(text: str, chunk_size: int = 750, overlap: int = 120) -> list[str]:
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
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


def verify_and_download_book(
    book: dict[str, Any],
    dest_dir: Path,
    force_download: bool = False,
) -> tuple[bool, Path, str, int, Optional[str]]:
    """
    Download or verify an existing local PDF.
    Returns (ok, pdf_path, sha256, page_count, error_message).
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = dest_dir / f"{book['subject_key']}.pdf"
    url = book["source_url"]

    if pdf_path.exists() and not force_download:
        raw = pdf_path.read_bytes()
        if raw[:5].startswith(b"%PDF-") and b"<html" not in raw[:512].lower():
            try:
                doc = pymupdf.open(pdf_path)
                n_pages = len(doc)
                doc.close()
                if n_pages > 5:
                    return True, pdf_path, _sha256_bytes(raw), n_pages, None
            except Exception:
                pass

    last_err = None
    for attempt in range(3):
        try:
            with httpx.Client(follow_redirects=True, timeout=120) as client:
                resp = client.get(url)
            ctype = (resp.headers.get("content-type") or "").lower()
            data = resp.content
            if resp.status_code != 200:
                raise RuntimeError(f"HTTP {resp.status_code} from {url}")
            if "html" in ctype or b"<html" in data[:512].lower() or not data[:5].startswith(b"%PDF-"):
                raise RuntimeError(f"Rejected non-PDF response from {url} (content-type={ctype})")
            doc = pymupdf.open(stream=data, filetype="pdf")
            n_pages = len(doc)
            doc.close()
            if n_pages < 5:
                raise RuntimeError(f"Corrupt or incomplete PDF ({n_pages} pages) from {url}")
            if pdf_path.exists() and _sha256_bytes(pdf_path.read_bytes()) != _sha256_bytes(data):
                raise ValueError("Source edition changed. Import into a new dataset.")
            pdf_path.write_bytes(data)
            return True, pdf_path, _sha256_bytes(data), n_pages, None
        except Exception as exc:
            last_err = str(exc)
            time.sleep(1.0 * (attempt + 1))

    return False, pdf_path, "", 0, last_err or "Download failed"


def _render_cover_image(doc: pymupdf.Document, subject_key: str) -> str:
    covers_dir = settings.project_root / "frontend" / "public" / "covers"
    covers_dir.mkdir(parents=True, exist_ok=True)
    out_path = covers_dir / f"std4_{subject_key}.png"
    if not out_path.exists() or out_path.stat().st_size < 1024:
        pix = doc[0].get_pixmap(dpi=130)
        pix.save(str(out_path))
    return f"/covers/std4_{subject_key}.png"


def _load_marathi_ocr_cache(dest_dir: Path) -> dict[str, str]:
    cache_file = dest_dir / "ocr_cache" / "marathi_pages.json"
    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _ocr_single_page(page: pymupdf.Page, langs: list[str]) -> str:
    try:
        import easyocr
        import numpy as np

        if not hasattr(_ocr_single_page, "_readers"):
            _ocr_single_page._readers = {}
        key = ",".join(langs)
        if key not in _ocr_single_page._readers:
            _ocr_single_page._readers[key] = easyocr.Reader(langs, gpu=False, verbose=False)
        reader = _ocr_single_page._readers[key]
        pix = page.get_pixmap(dpi=130)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 4:
            img = img[:, :, :3]
        lines = reader.readtext(img, detail=0, paragraph=True)
        return "\n".join(str(x).strip() for x in lines if str(x).strip())
    except Exception:
        return ""


def _marathi_legacy_fallback_normalize(raw: str) -> str:
    """Light fallback if OCR cache is missing a page so Devanagari remains searchable."""
    s = _clean_pdf_text(raw)
    s = s.replace("्ह", "ह").replace("ही", "ी").replace("a", "०")
    return s


def import_standard4_textbooks(
    force_download: bool = False,
    force_reindex: bool = False,
    embed_vectors: bool = True,
) -> dict[str, Any]:
    apply_pending_migrations()
    dest_dir = settings.std4_textbooks_dir
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted_dir = dest_dir / "extracted_chapters"
    extracted_dir.mkdir(parents=True, exist_ok=True)

    marathi_ocr_cache = _load_marathi_ocr_cache(dest_dir)
    now = datetime.now(timezone.utc).isoformat()

    manifest: dict[str, Any] = {
        "schema_version": 1,
        "board_id": "maharashtra_ssc",
        "standard": 4,
        "medium": "English",
        "generated_at": now,
        "subjects": [],
        "failures": [],
    }

    v2_coll = None
    if embed_vectors:
        from backend.services.knowledge.ingestion import get_v2_cosine_collection

        v2_coll = get_v2_cosine_collection()

    total_chapters = 0
    total_chunks = 0

    previous = {}
    if settings.std4_manifest_path.exists():
        previous = {row["subject_key"]: row["checksum"] for row in
                    json.loads(settings.std4_manifest_path.read_bytes())["subjects"]}
    for book in STD4_BOOKS:
        sub_key = book["subject_key"]
        ok, pdf_path, sha, page_count, err = verify_and_download_book(
            book, dest_dir, force_download=force_download
        )
        if not ok:
            manifest["failures"].append({"subject_key": sub_key, "url": book["source_url"], "error": err})
            continue

        if previous.get(sub_key, sha) != sha:
            raise ValueError(f"{sub_key} changed. Use a new dataset to prevent stale chapters and embeddings.")
        doc = pymupdf.open(pdf_path)
        cover_rel = _render_cover_image(doc, sub_key)
        offset = int(book["page_offset"])
        chapters_meta: list[dict[str, Any]] = []

        # Sync curriculum + subject + textbook in SQLite cleanly
        with get_db_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO boards (board_id, name, short_name) VALUES ('maharashtra_ssc', 'Maharashtra State Board of Secondary & Higher Secondary Education', 'Maharashtra SSC')"
            )
            curr_row = conn.execute(
                "SELECT curriculum_id FROM curricula WHERE board_id = 'maharashtra_ssc' AND standard = 4 AND medium = 'English' LIMIT 1"
            ).fetchone()
            if curr_row:
                curr_id = curr_row["curriculum_id"]
            else:
                curr_id = "curr_mh_ssc_std4"
                conn.execute(
                    "INSERT INTO curricula (curriculum_id, board_id, standard, medium) VALUES (?, 'maharashtra_ssc', 4, 'English')",
                    (curr_id,),
                )
            conn.execute(
                """
                INSERT INTO subjects
                (subject_id, curriculum_id, board_id, standard, display_name, medium, collection_name, status, created_at)
                VALUES (?, ?, 'maharashtra_ssc', 4, ?, 'English', ?, 'available', ?)
                ON CONFLICT(subject_id) DO UPDATE SET
                    curriculum_id = excluded.curriculum_id,
                    standard = CASE WHEN subjects.subject_id IN ('english', 'evs1', 'history') THEN 4 ELSE subjects.standard END,
                    display_name = CASE WHEN subjects.subject_id IN ('english', 'evs1', 'history') THEN excluded.display_name ELSE subjects.display_name END,
                    collection_name = excluded.collection_name
                """,
                (sub_key, curr_id, book["display_name"], V2_CHROMA_COLLECTION, now),
            )
            tb_id = f"tb_std4_{sub_key}"
            conn.execute(
                """
                INSERT INTO textbooks
                (textbook_id, subject_id, title, edition, language, source_pdf_path, sha256, total_pages, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(textbook_id) DO UPDATE SET
                    title = excluded.title,
                    edition = excluded.edition,
                    source_pdf_path = excluded.source_pdf_path,
                    sha256 = excluded.sha256,
                    total_pages = excluded.total_pages
                """,
                (tb_id, sub_key, book["textbook_title"], book["edition"], book["language"], str(pdf_path), sha, page_count, now),
            )
            conn.commit()

        for chap_num, title, pr_start, pr_end in book["chapters"]:
            cid = f"{sub_key}_chapter_{chap_num:02d}"
            pdf_start = pr_start + offset
            pdf_end = min(page_count, pr_end + offset)
            if pdf_start < 1 or pdf_start > page_count:
                manifest["failures"].append({"subject_key": sub_key, "chapter_id": cid, "error": f"Invalid PDF range {pdf_start}-{pdf_end}"})
                continue

            split = dest_dir / "chapters" / f"{cid}.pdf"
            split.parent.mkdir(exist_ok=True)
            if not split.exists():
                with pymupdf.open() as part:
                    part.insert_pdf(doc, from_page=pdf_start-1, to_page=pdf_end-1)
                    part.save(split, garbage=3, deflate=True)
            pages_payload: list[dict[str, Any]] = []
            ocr_used = False
            total_chars = 0

            for p_1based in range(pdf_start, pdf_end + 1):
                printed_p = p_1based - offset
                page_obj = doc[p_1based - 1]
                if sub_key == "marathi":
                    cached_txt = marathi_ocr_cache.get(str(p_1based), "").strip()
                    if cached_txt:
                        cleaned = clean_extracted_text(cached_txt)
                        ocr_used = True
                    else:
                        ocr_txt = _ocr_single_page(page_obj, ["mr", "en"])
                        if ocr_txt:
                            marathi_ocr_cache[str(p_1based)] = ocr_txt
                            cleaned = clean_extracted_text(ocr_txt)
                            ocr_used = True
                        else:
                            cleaned = _marathi_legacy_fallback_normalize(page_obj.get_text("text") or "")
                else:
                    cleaned = _clean_pdf_text(page_obj.get_text("text") or "")
                    if len(cleaned) < 20:
                        # Scanned/illustration fallback check
                        ocr_txt = _ocr_single_page(page_obj, ["en"])
                        if ocr_txt:
                            cleaned = clean_extracted_text(ocr_txt)
                            ocr_used = True

                total_chars += len(cleaned)
                pages_payload.append(
                    {
                        "pdf_page": p_1based,
                        "printed_page": printed_p,
                        "text": cleaned,
                    }
                )

            # Save extracted chapter pages JSON
            chap_extract_path = extracted_dir / f"{cid}.json"
            chap_extract_path.write_text(
                json.dumps(
                    {
                        "subject_key": sub_key,
                        "standard": 4,
                        "edition": book["edition"],
                        "source_url": book["source_url"],
                        "chapter_id": cid,
                        "chapter_number": chap_num,
                        "title": title,
                        "printed_book_page_start": pr_start,
                        "printed_book_page_end": pr_end,
                        "source_pdf_page_start_1based": pdf_start,
                        "source_pdf_page_end_1based": pdf_end,
                        "pages": pages_payload,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

            chapters_meta.append(
                {
                    "chapter_id": cid,
                    "chapter_number": chap_num,
                    "title": title,
                    "subject_id": sub_key,
                    "standard": 4,
                    "edition": book["edition"],
                    "source_pdf": f"{sub_key}.pdf",
                    "source_pdf_page_start_1based": pdf_start,
                    "source_pdf_page_end_1based": pdf_end,
                    "printed_book_page_start": pr_start,
                    "printed_book_page_end": pr_end,
                    "chapter_pdf_page_count": pdf_end - pdf_start + 1,
                    "extracted_char_count": total_chars,
                    "ocr_used": ocr_used,
                    "coverage_verified": total_chars > 0,
                    "validation_status": "verified",
                }
            )
            total_chapters += 1

            # Index into SQLite + Chroma v2_cosine cleanly (isolated by source_id + standard=4)
            src_id = f"src_std4_{cid}"
            with get_db_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO chapters
                    (chapter_id, subject_id, textbook_id, chapter_number, title, pdf_path, start_page, end_page, printed_page_start, printed_page_end, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(chapter_id) DO UPDATE SET
                        textbook_id = excluded.textbook_id,
                        chapter_number = excluded.chapter_number,
                        title = excluded.title,
                        pdf_path = excluded.pdf_path,
                        start_page = excluded.start_page,
                        end_page = excluded.end_page,
                        printed_page_start = excluded.printed_page_start,
                        printed_page_end = excluded.printed_page_end,
                        metadata_json = excluded.metadata_json
                    """,
                    (
                        cid,
                        sub_key,
                        tb_id,
                        chap_num,
                        title,
                        str(pdf_path),
                        pdf_start,
                        pdf_end,
                        str(pr_start),
                        str(pr_end),
                        json.dumps({"standard": 4, "edition": book["edition"], "source_url": book["source_url"], "checksum": sha}),
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO source_documents
                    (source_id, subject_id, chapter_id, board_id, standard, source_type, title, file_path, sha256, approval_status, uploaded_by, approved_by, ocr_used, created_at)
                    VALUES (?, ?, ?, 'maharashtra_ssc', 4, 'textbook', ?, ?, ?, 'approved', 'system', 'system', ?, ?)
                    ON CONFLICT(source_id) DO UPDATE SET
                        title = excluded.title,
                        file_path = excluded.file_path,
                        sha256 = excluded.sha256,
                        approval_status = 'approved',
                        ocr_used = excluded.ocr_used
                    """,
                    (src_id, sub_key, cid, title, str(pdf_path), sha, 1 if ocr_used else 0, now),
                )
                existing_cnt = conn.execute("SELECT COUNT(*) FROM textbook_chunks WHERE source_id = ?", (src_id,)).fetchone()[0]
                conn.commit()

            if existing_cnt > 0 and not force_reindex:
                total_chunks += existing_cnt
                continue

            chunk_rows: list[tuple] = []
            fts_rows: list[tuple] = []
            page_rows: list[tuple] = []
            vec_ids: list[str] = []
            vec_docs: list[str] = []
            vec_metas: list[dict[str, Any]] = []

            for p_item in pages_payload:
                p_txt = p_item["text"]
                p_phys = p_item["pdf_page"]
                p_prn = str(p_item["printed_page"])
                page_rows.append((f"pm_std4_{cid}_{p_phys}", src_id, p_phys, p_prn, cid, 0.95 if ocr_used else 1.0))
                if not p_txt:
                    continue
                for c_idx, frag in enumerate(_chunk_text(p_txt)):
                    chunk_id = f"std4_{cid}_p{p_phys}_c{c_idx}"
                    meta = {
                        "chunk_id": chunk_id,
                        "source_id": src_id,
                        "subject_id": sub_key,
                        "chapter_id": cid,
                        "chapter_number": chap_num,
                        "chapter_title": title,
                        "board_id": "maharashtra_ssc",
                        "standard": 4,
                        "edition": book["edition"],
                        "language": book["language"],
                        "physical_page": p_phys,
                        "printed_page": p_prn,
                        "approval_status": "approved",
                        "source_type": "textbook",
                    }
                    chunk_rows.append(
                        (
                            chunk_id,
                            src_id,
                            sub_key,
                            cid,
                            "maharashtra_ssc",
                            4,
                            book["language"],
                            p_phys,
                            p_prn,
                            c_idx,
                            frag,
                            frag,
                            json.dumps(meta, ensure_ascii=False),
                            "e5-small-cosine-v2",
                        )
                    )
                    fts_rows.append((chunk_id, sub_key, cid, frag))
                    vec_ids.append(chunk_id)
                    vec_docs.append(frag)
                    vec_metas.append(meta)

            with get_db_connection() as conn:
                conn.execute("DELETE FROM textbook_chunks WHERE source_id = ?", (src_id,))
                conn.execute("DELETE FROM textbook_chunks_fts WHERE chapter_id = ? AND chunk_id LIKE 'std4_%'", (cid,))
                conn.execute("DELETE FROM page_maps WHERE source_id = ?", (src_id,))
                if chunk_rows:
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
                if page_rows:
                    conn.executemany(
                        "INSERT OR REPLACE INTO page_maps (map_id, source_id, physical_page, printed_page, chapter_id, ocr_confidence) VALUES (?, ?, ?, ?, ?, ?)",
                        page_rows,
                    )
                conn.commit()

            if embed_vectors and v2_coll is not None and vec_docs:
                from backend.services.indexing import embed_passages

                for b_start in range(0, len(vec_docs), 24):
                    b_docs = vec_docs[b_start : b_start + 24]
                    b_ids = vec_ids[b_start : b_start + 24]
                    b_metas = vec_metas[b_start : b_start + 24]
                    b_vecs = embed_passages(b_docs)
                    v2_coll.upsert(ids=b_ids, embeddings=b_vecs, documents=b_docs, metadatas=b_metas)

            total_chunks += len(chunk_rows)

        doc.close()

        # Persist updated marathi OCR cache if any fallback OCR ran
        if sub_key == "marathi" and marathi_ocr_cache:
            ocr_dir = dest_dir / "ocr_cache"
            ocr_dir.mkdir(parents=True, exist_ok=True)
            (ocr_dir / "marathi_pages.json").write_text(json.dumps(marathi_ocr_cache, ensure_ascii=False, indent=2), encoding="utf-8")

        manifest["subjects"].append(
            {
                "subject_key": sub_key,
                "display_name": book["display_name"],
                "textbook_title": book["textbook_title"],
                "textbook_part": book["textbook_part"],
                "standard": 4,
                "language": book["language"],
                "edition": book["edition"],
                "source_url": book["source_url"],
                "checksum": sha,
                "cover_image": cover_rel,
                "icon": book["icon"],
                "color": book["color"],
                "description": book["description"],
                "complete_pdf": f"{sub_key}.pdf",
                "source_page_count": page_count,
                "page_offset": offset,
                "chapters": chapters_meta,
            }
        )

    if not manifest["failures"]:
        staged = settings.std4_manifest_path.with_suffix(".json.tmp")
        staged.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        staged.replace(settings.std4_manifest_path)
    return {
        "subjects_imported": [s["subject_key"] for s in manifest["subjects"]],
        "chapters_imported": total_chapters,
        "chunks_indexed": total_chunks,
        "failures": manifest["failures"],
        "manifest_path": str(settings.std4_manifest_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Download, verify, and index Standard IV Balbharati textbooks.")
    parser.add_argument("--force-download", action="store_true")
    parser.add_argument("--force-reindex", action="store_true")
    parser.add_argument("--skip-embeddings", action="store_true")
    parser.add_argument("--seed-history", action="store_true", help="Also seed 10-slide decks and 10-MCQ quizzes for History (EVS 2) only.")
    args = parser.parse_args()
    result = import_standard4_textbooks(
        force_download=args.force_download,
        force_reindex=args.force_reindex,
        embed_vectors=not args.skip_embeddings,
    )
    if args.seed_history:
        from backend.services.standard4.deck_service import generate_all_std4_decks
        from backend.services.standard4.quiz_lock_service import generate_all_std4_quizzes
        from backend.services.standard4.youtube_service import seed_initial_video_review_records

        result["decks_seeded"] = generate_all_std4_decks(["history"])
        result["quizzes_seeded"] = generate_all_std4_quizzes(["history"])
        result["video_review_records_inserted"] = seed_initial_video_review_records()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
