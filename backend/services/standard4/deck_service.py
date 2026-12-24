"""
Ten-Slide Interactive Chapter Deck Service & Server-Owned Progress Tracker.

Generates, validates, stores, and pins 10-slide lessons per chapter grounded in verified
Standard IV textbook pages. Enforces 9% per unique viewed slide (90% max from slides alone;
100% only upon quiz completion).
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.services.knowledge.sanitizer import sanitize_evidence_text
from backend.services.standard4.catalog_std4 import (
    get_std4_chapter,
    get_std4_subject,
    get_std4_subjects,
    normalize_std4_subject_key,
    resolve_std4_chapter_id,
)

SLIDE_ROLES = [
    "opening_hook",
    "main_idea",
    "scene_1",
    "scene_2",
    "scene_3",
    "scene_4",
    "scene_5",
    "prediction_activity",
    "daily_life",
    "recap",
]


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_chapter_pages(subject_id: str, chapter_id: str) -> list[dict[str, Any]]:
    """Load verified extracted pages for a chapter from JSON cache or SQLite textbook_chunks."""
    resolved = resolve_std4_chapter_id(chapter_id, subject_id)
    canon_cid = resolved[1] if resolved else chapter_id
    p = settings.std4_textbooks_dir / "extracted_chapters" / f"{canon_cid}.json"
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            pages = data.get("pages") or []
            if pages:
                return pages
        except Exception:
            pass

    # Fallback to SQLite textbook_chunks grouped by page
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT physical_page, printed_page, content
            FROM textbook_chunks
            WHERE subject_id = ? AND chapter_id = ? AND standard = 4
            ORDER BY physical_page ASC, chunk_index ASC
            """,
            (normalize_std4_subject_key(subject_id), canon_cid),
        ).fetchall()
    by_page: dict[int, dict[str, Any]] = {}
    for r in rows:
        pp = int(r["physical_page"] or 1)
        pr = int(r["printed_page"]) if str(r["printed_page"] or "").isdigit() else pp
        if pp not in by_page:
            by_page[pp] = {"pdf_page": pp, "printed_page": pr, "text": r["content"]}
        else:
            by_page[pp]["text"] += "\n" + r["content"]
    return list(by_page.values())


def _split_sentences(text: str, is_marathi: bool = False) -> list[str]:
    clean = " ".join(sanitize_evidence_text(text or "").split())
    if not clean:
        return []
    # Split cleanly at sentence punctuation including Devanagari danda
    raw_parts = re.split(r"(?<=[.!?।॥])\s+|\n+", clean)
    out: list[str] = []
    for part in raw_parts:
        s = part.strip(" -•·\t")
        if len(s) < 18:
            continue
        # Skip noisy textbook metadata boilerplate
        if re.search(r"(?i)^(unit\s+(one|two|three|four)|for\s+the\s+teacher|exercises?\b|activity\s*:?\s*$|\d+\s*$)", s):
            continue
        if is_marathi and not re.search(r"[\u0900-\u097F]", s):
            continue
        out.append(s[:340])
    return out


def _pick_page_snippet(pages: list[dict[str, Any]], idx: int, is_marathi: bool) -> tuple[str, int]:
    if not pages:
        return ("", 1)
    p = pages[idx % len(pages)]
    sents = _split_sentences(p.get("text", ""), is_marathi=is_marathi)
    if not sents:
        # Look across all pages if this single page was mostly artwork
        for alt in pages:
            sents = _split_sentences(alt.get("text", ""), is_marathi=is_marathi)
            if sents:
                return (" ".join(sents[:2]), int(alt.get("printed_page") or alt.get("pdf_page") or 1))
        raw = " ".join((p.get("text") or "").split())[:260]
        return (raw, int(p.get("printed_page") or p.get("pdf_page") or 1))
    return (" ".join(sents[:2]), int(p.get("printed_page") or p.get("pdf_page") or 1))


def _build_visual_hint(subject_id: str, title: str, slide_num: int) -> tuple[str, dict[str, Any]]:
    sub = normalize_std4_subject_key(subject_id)
    if sub == "mathematics":
        tl = title.lower()
        if "fraction" in tl:
            return "fraction_bar", {"numerator": 3, "denominator": 4, "label": "Fraction Visual"}
        if "angle" in tl or "shape" in tl or "symmetry" in tl:
            return "geometry_card", {"shape": "Right Angle & Shapes", "caption": title}
        if "time" in tl:
            return "clock_card", {"hour": 3, "minute": 15, "caption": title}
        return "math_steps_card", {"topic": title, "step": f"Step {max(1, slide_num - 2)}"}
    if sub == "history":
        return "history_scene", {"era": "Std IV Shivachhatrapati", "caption": title}
    if sub == "evs1":
        return "science_card", {"topic": title, "badge": "Observe & Explore"}
    if sub == "marathi":
        return "marathi_card", {"topic": title, "badge": "मराठी पाठ"}
    return "story_card", {"topic": title, "badge": "English Balbharati"}


def _build_deterministic_ten_slides(
    subject_id: str,
    chapter_id: str,
    chapter_title: str,
    chapter_number: int,
    printed_start: int,
    printed_end: int,
    pages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    sub = normalize_std4_subject_key(subject_id)
    is_mr = sub == "marathi"
    lang = "mr" if is_mr else "en"

    # Gather rich distinct factual snippets across chapter pages
    all_snippets: list[tuple[str, int]] = []
    seen_txt: set[str] = set()
    for p in pages:
        pr = int(p.get("printed_page") or p.get("pdf_page") or printed_start)
        for s in _split_sentences(p.get("text", ""), is_marathi=is_mr):
            norm = s[:60].lower()
            if norm not in seen_txt:
                seen_txt.add(norm)
                all_snippets.append((s, pr))

    def get_snip(slot: int, fallback_prefix: str) -> tuple[str, int]:
        if slot < len(all_snippets):
            return all_snippets[slot]
        if all_snippets:
            return all_snippets[slot % len(all_snippets)]
        p_txt, p_num = _pick_page_snippet(pages, slot, is_mr)
        return (p_txt or f"{fallback_prefix}: {chapter_title}", p_num)

    s0, p0 = get_snip(0, chapter_title)
    s1, p1 = get_snip(1, chapter_title)
    s2, p2 = get_snip(2, chapter_title)
    s3, p3 = get_snip(3, chapter_title)
    s4, p4 = get_snip(4, chapter_title)
    s5, p5 = get_snip(5, chapter_title)
    s6, p6 = get_snip(6, chapter_title)
    s7, p7 = get_snip(7, chapter_title)
    s8, p8 = get_snip(8, chapter_title)

    # Extract meaningful key words for Slide 8 interactive prediction/check
    words_pool = [
        w for w in re.findall(r"[\u0900-\u097F]{3,}|[A-Za-z]{4,}", f"{s1} {s2} {s3}")
        if w.lower() not in {"this", "that", "with", "from", "they", "were", "have", "what", "when", "about", "there", "their", "which"}
    ]
    focus_word = words_pool[0] if words_pool else chapter_title.split()[0]
    distractors = [w for w in words_pool[1:12] if w.lower() != focus_word.lower()][:3]
    while len(distractors) < 3:
        pad = (["अभ्यास", "निसर्ग", "शाळा", "मित्र"] if is_mr else ["Observation", "Practice", "Discovery", "Review"])[len(distractors)]
        if pad not in distractors and pad != focus_word:
            distractors.append(pad)
    pred_options = [focus_word] + distractors[:3]

    if is_mr:
        slide_specs = [
            (1, "opening_hook", f"ओळख: {chapter_title}", f"तुम्ही कधी '{chapter_title}' याबद्दल विचार केला आहे का? चला, या पाठाची गोष्ट एकत्र समजूया!\n\n{s0}", p0),
            (2, "main_idea", "मुख्य कल्पना (Main Idea)", f"या पाठात आपण '{chapter_title}' मधील महत्त्वाचे विचार व नवीन शब्द शिकणार आहोत.\n\n{s1}", p1),
            (3, "scene_1", "भाग १: सुरुवात आणि प्रसंग", f"पुस्तकाच्या पान {p2} वर काय सांगितले आहे ते नीट वाचूया:\n\n{s2}", p2),
            (4, "scene_2", "भाग २: महत्त्वाचे वर्णन", f"या प्रसंगातून आपल्याला नवीन माहिती आणि अर्थ समजतो:\n\n{s3}", p3),
            (5, "scene_3", "भाग ३: संवाद आणि उदाहरण", f"पाठातील पुढील भाग काळजीपूर्वक वाचा:\n\n{s4}", p4),
            (6, "scene_4", "भाग ४: शब्दांचा आणि भाषेचा अभ्यास", f"या पाठात वापरलेले सुंदर शब्द आणि वाक्यरचना पहा:\n\n{s5}", p5),
            (7, "scene_5", "भाग ५: पाठाचा मुख्य मुद्दा", f"पुढे काय घडते किंवा कवी/लेखक काय सांगतात ते पाहूया:\n\n{s6}", p6),
            (8, "prediction_activity", "अंदाज करा आणि सराव करा!", f"आता तुमचा विचार वापरण्याची वेळ! या पाठातील महत्त्वाचा घटक ओळखा:\n\n{s7}", p7),
            (9, "daily_life", "आपल्या दैनंदिन जीवनाशी संबंध", f"'{chapter_title}' मधील ही गोष्ट आपल्या रोजच्या आयुष्यात आणि शाळेत कशी उपयोगी पडते?\n\n{s8}", p8),
            (10, "recap", "थोडक्यात उजळणी (Recap)", f"शाब्बास! आपण '{chapter_title}' चे सर्व महत्त्वाचे मुद्दे अभ्यासले:\n• मुख्य मुद्दा: {s0[:140]}\n• महत्त्वाची शिकवण: {s1[:140]}\n\nआता खालील व्हिडिओ पाहू शकता आणि 'Start Quiz' दाबून प्रश्नमंजुषा सोडवा!", p0),
        ]
        pred_prompt = f"या पाठाशी ('{chapter_title}') संबंधित मुख्य शब्द किंवा कल्पना निवडा:"
        pred_feedback = f"छान! '{focus_word}' हा या पाठातील महत्त्वाचा शब्द आहे (पान {p7})."
    elif sub == "history":
        slide_specs = [
            (1, "opening_hook", f"Step Back in Time: {chapter_title}", f"Imagine Maharashtra hundreds of years ago. What problem or turning point shaped **{chapter_title}**?\n\n{s0}", p0),
            (2, "main_idea", "What Happened & Why It Matters", f"In Chapter {chapter_number}, **{chapter_title}**, we learn the real events from our textbook:\n\n{s1}", p1),
            (3, "scene_1", "Scene 1: Setting the Stage", f"From textbook page {p2}:\n\n{s2}", p2),
            (4, "scene_2", "Scene 2: Key Action & Courage", f"Look closely at what took place next (page {p3}):\n\n{s3}", p3),
            (5, "scene_3", "Scene 3: Important People & Places", f"Let's note the real names and places mentioned on page {p4}:\n\n{s4}", p4),
            (6, "scene_4", "Scene 4: Strategy & Determination", f"How were difficulties overcome? Textbook page {p5} explains:\n\n{s5}", p5),
            (7, "scene_5", "Scene 5: Turning Point", f"Here is the major result described on page {p6}:\n\n{s6}", p6),
            (8, "prediction_activity", "Think Like a Historian!", f"Pause and predict! Based on the events we just read (page {p7}):\n\n{s7}", p7),
            (9, "daily_life", "Why We Remember This Today", f"**{chapter_title}** teaches us courage, fairness, and care for people—values we still practice in our community today.\n\n{s8}", p8),
            (10, "recap", "Chapter Recap — Ready for Quiz!", f"Well done! Here is your quick recap of **{chapter_title}** (pp. {printed_start}–{printed_end}):\n• Opening event: {s0[:130]}\n• Key outcome: {s6[:130]}\n\nYou can watch the optional video below or start your 10-question quiz!", p0),
        ]
        pred_prompt = f"Which key historical term belongs directly to {chapter_title}?"
        pred_feedback = f"Great thinking! '{focus_word}' appears right in this lesson (page {p7})."
    elif sub == "mathematics":
        slide_specs = [
            (1, "opening_hook", f"Math Mystery: {chapter_title}", f"Where do we spot **{chapter_title}** in everyday games, shops, or shapes around us?\n\n{s0}", p0),
            (2, "main_idea", "The Big Math Idea", f"In Chapter {chapter_number} (**{chapter_title}**), let's understand the core rule clearly:\n\n{s1}", p1),
            (3, "scene_1", "Worked Example 1", f"Let's look at the textbook example on page {p2}:\n\n{s2}", p2),
            (4, "scene_2", "Step-by-Step Method", f"Follow this careful step from page {p3}:\n\n{s3}", p3),
            (5, "scene_3", "Worked Example 2", f"Try reading another example carefully (page {p4}):\n\n{s4}", p4),
            (6, "scene_4", "Watch Out for Tricky Spots!", f"Good mathematicians check units and digits carefully (page {p5}):\n\n{s5}", p5),
            (7, "scene_5", "Putting Ideas Together", f"See how this rule helps solve bigger problems (page {p6}):\n\n{s6}", p6),
            (8, "prediction_activity", "Predict & Solve!", f"Test your thinking before checking! Look at this clue from page {p7}:\n\n{s7}", p7),
            (9, "daily_life", "Math in Daily Life", f"Whether counting money, measuring ribbons, sharing snacks, or reading a clock, **{chapter_title}** helps every day!\n\n{s8}", p8),
            (10, "recap", "Math Recap & Quiz Ready!", f"Awesome effort on **{chapter_title}** (pp. {printed_start}–{printed_end})!\n• Key rule: {s1[:130]}\n• Remember: {s5[:130]}\n\nExplore the optional video or click Start Quiz!", p0),
        ]
        pred_prompt = f"Which concept word belongs to {chapter_title}?"
        pred_feedback = f"Nice work! '{focus_word}' is a key part of {chapter_title} (page {p7})."
    elif sub == "evs1":
        slide_specs = [
            (1, "opening_hook", f"Look Around You: {chapter_title}", f"Have you ever wondered about **{chapter_title}** in nature, home, or our neighbourhood?\n\n{s0}", p0),
            (2, "main_idea", "Core Science & Surroundings Idea", f"In Lesson {chapter_number} (**{chapter_title}**), here is the big idea from page {p1}:\n\n{s1}", p1),
            (3, "scene_1", "Observe Carefully (Part 1)", f"Look at what happens in the world around us (page {p2}):\n\n{s2}", p2),
            (4, "scene_2", "How Things Work (Part 2)", f"Notice this important fact from page {p3}:\n\n{s3}", p3),
            (5, "scene_3", "Explore Deeper (Part 3)", f"Let's discover another detail on page {p4}:\n\n{s4}", p4),
            (6, "scene_4", "Care & Responsibility", f"Look at what we should protect or practice (page {p5}):\n\n{s5}", p5),
            (7, "scene_5", "Key Examples from Textbook", f"Remember these real examples on page {p6}:\n\n{s6}", p6),
            (8, "prediction_activity", "Observe & Predict!", f"What do you think happens here? Check this clue from page {p7}:\n\n{s7}", p7),
            (9, "daily_life", "In Our Home & Neighbourhood", f"**{chapter_title}** helps us care for water, health, safety, and nature right where we live.\n\n{s8}", p8),
            (10, "recap", "EVS Recap — Ready for Quiz!", f"Great job exploring **{chapter_title}** (pp. {printed_start}–{printed_end})!\n• Main discovery: {s1[:130]}\n• Daily action: {s5[:130]}\n\nWatch the optional video or start your 10-question quiz!", p0),
        ]
        pred_prompt = f"Which word fits what we observed in {chapter_title}?"
        pred_feedback = f"Spot on! '{focus_word}' is right from page {p7} of our lesson."
    else:  # english
        slide_specs = [
            (1, "opening_hook", f"Story & Poem Spark: {chapter_title}", f"Get ready to enjoy **{chapter_title}**! Listen, imagine the scene, and ask what happens first:\n\n{s0}", p0),
            (2, "main_idea", "Main Theme & Characters", f"Here is the heart of **{chapter_title}** (page {p1}):\n\n{s1}", p1),
            (3, "scene_1", "Reading Part 1", f"Let's read closely from page {p2}:\n\n{s2}", p2),
            (4, "scene_2", "Reading Part 2", f"See what unfolds next on page {p3}:\n\n{s3}", p3),
            (5, "scene_3", "Words & Expressions", f"Notice the expressive words on page {p4}:\n\n{s4}", p4),
            (6, "scene_4", "Dialogue & Details", f"Read how characters speak and act (page {p5}):\n\n{s5}", p5),
            (7, "scene_5", "Understanding the Message", f"What important lesson or twist appears on page {p6}?\n\n{s6}", p6),
            (8, "prediction_activity", "Predict & Build Your Vocabulary!", f"Pause and guess! Think about this clue from page {p7}:\n\n{s7}", p7),
            (9, "daily_life", "Using This Lesson in Daily Life", f"How can we use the ideas and kind habits from **{chapter_title}** at home and in school?\n\n{s8}", p8),
            (10, "recap", "Lesson Recap — Quiz Time!", f"Wonderful reading of **{chapter_title}** (pp. {printed_start}–{printed_end})!\n• Opening: {s0[:130]}\n• Takeaway: {s6[:130]}\n\nEnjoy the optional video below or click Start Quiz!", p0),
        ]
        pred_prompt = f"Pick the key word connected to {chapter_title}:"
        pred_feedback = f"Well done! '{focus_word}' comes from {chapter_title} (page {p7})."

    slides: list[dict[str, Any]] = []
    for num, role, s_title, body, src_page in slide_specs:
        v_type, v_payload = _build_visual_hint(sub, chapter_title, num)
        clean_body = re.sub(r"\n{3,}", "\n\n", body).strip()
        speech_txt = re.sub(r"[*_#`•]", " ", clean_body)
        speech_txt = " ".join(speech_txt.split())
        slide_obj: dict[str, Any] = {
            "slide_number": num,
            "slide_id": f"slide_{num:02d}",
            "role": role,
            "title": s_title,
            "body": clean_body,
            "speech_text": speech_txt,
            "language": lang,
            "key_fact": clean_body.splitlines()[-1][:220] if clean_body else chapter_title,
            "source_pages": [int(src_page)],
            "visual_type": v_type,
            "visual_payload": v_payload,
        }
        if num == 8:
            slide_obj["interactive_prompt"] = pred_prompt
            slide_obj["options"] = pred_options
            slide_obj["expected_option"] = focus_word
            slide_obj["feedback_hint"] = pred_feedback
        slides.append(slide_obj)
    return slides


def validate_deck_slides(slides: list[dict[str, Any]], expected_lang: str, printed_start: int, printed_end: int) -> None:
    if len(slides) != 10:
        raise ValueError(f"Deck must have exactly 10 slides, got {len(slides)}.")
    for idx, sl in enumerate(slides, 1):
        if int(sl.get("slide_number", 0)) != idx:
            raise ValueError(f"Slide {idx} has mismatched slide_number {sl.get('slide_number')}.")
        if not str(sl.get("title") or "").strip() or not str(sl.get("body") or "").strip():
            raise ValueError(f"Slide {idx} has empty title or body.")
        if expected_lang == "mr" and not re.search(r"[\u0900-\u097F]", str(sl.get("body") or "")):
            raise ValueError(f"Marathi slide {idx} must contain Marathi Devanagari text.")
        for pg in sl.get("source_pages") or []:
            if int(pg) < max(1, printed_start - 1) or int(pg) > printed_end + 1:
                raise ValueError(f"Slide {idx} references out-of-range page {pg} (expected {printed_start}-{printed_end}).")


def ensure_chapter_deck(
    subject_id: str,
    chapter_id: str,
    version: Optional[int] = None,
    use_ai_enrichment: bool = False,
) -> dict[str, Any]:
    """Return existing published deck or generate, validate, and store a 10-slide deck."""
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError(f"Chapter '{chapter_id}' not found under subject '{subject_id}'.")
    subj = get_std4_subject(ch.subject_id)
    if not subj:
        raise ValueError(f"Subject '{subject_id}' not found.")

    sub_key = subj.subject_id
    cid = ch.chapter_id

    with get_db_connection() as conn:
        if version is not None:
            row = conn.execute(
                "SELECT * FROM chapter_decks WHERE subject_id = ? AND chapter_id = ? AND version = ?",
                (sub_key, cid, version),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM chapter_decks WHERE subject_id = ? AND chapter_id = ? AND status = 'published' ORDER BY version DESC LIMIT 1",
                (sub_key, cid),
            ).fetchone()
        if row:
            d = dict(row)
            d["slides"] = json.loads(d.pop("slides_json"))
            d["source_pages"] = json.loads(d.pop("source_pages_json"))
            return d

    pages = _load_chapter_pages(sub_key, cid)
    pr_start = ch.printed_book_page_start or 1
    pr_end = ch.printed_book_page_end or max(pr_start, pr_start + len(pages) - 1)
    expected_lang = "mr" if sub_key == "marathi" else "en"

    slides = _build_deterministic_ten_slides(
        subject_id=sub_key,
        chapter_id=cid,
        chapter_title=ch.title,
        chapter_number=ch.chapter_number,
        printed_start=pr_start,
        printed_end=pr_end,
        pages=pages,
    )

    # Optional AI enrichment when explicitly requested & Groq configured (never blocks deterministic build)
    if use_ai_enrichment:
        try:
            from backend.services.models.gateway import get_model_gateway
            gw = get_model_gateway()
            if gw.configured():
                excerpt_blob = "\n".join(f"[p.{p.get('printed_page')}] {p.get('text','')[:350]}" for p in pages[:4])
                prompt = [
                    {
                        "role": "system",
                        "content": (
                            "You create child-friendly (ages 9-10) Maharashtra Std IV educational summaries. "
                            "Given verified textbook excerpts, return a JSON object with keys 'hook' and 'recap' in plain text."
                        ),
                    },
                    {"role": "user", "content": f"Chapter: {ch.title} ({sub_key})\nExcerpts:\n{excerpt_blob}"},
                ]
                resp = gw.generate(prompt, tier="fast", temperature=0.25, max_tokens=260, is_demo_manual=True)
                parsed = json.loads(re.sub(r"^\x60{3}(?:json)?|\x60{3}$", "", resp.content.strip()))
                if isinstance(parsed, dict) and parsed.get("hook"):
                    slides[0]["body"] = str(parsed["hook"])[:400]
                    slides[0]["speech_text"] = slides[0]["body"]
        except Exception:
            pass

    validate_deck_slides(slides, expected_lang=expected_lang, printed_start=pr_start, printed_end=pr_end)

    all_pages = sorted({int(p) for s in slides for p in s.get("source_pages", [])})
    deck_id = f"deck_{sub_key}_{cid}_v1"
    now = _utcnow()

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO chapter_decks
            (deck_id, subject_id, chapter_id, standard, version, status, title, language, source_url, edition, source_pages_json, slides_json, created_at)
            VALUES (?, ?, ?, 4, 1, 'published', ?, ?, '', 'Maharashtra State Board Std IV', ?, ?, ?)
            """,
            (
                deck_id,
                sub_key,
                cid,
                ch.title,
                expected_lang,
                json.dumps(all_pages),
                json.dumps(slides, ensure_ascii=False),
                now,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM chapter_decks WHERE subject_id = ? AND chapter_id = ? AND version = 1",
            (sub_key, cid),
        ).fetchone()
    d = dict(row)
    d["slides"] = json.loads(d.pop("slides_json"))
    d["source_pages"] = json.loads(d.pop("source_pages_json"))
    return d


def generate_all_std4_decks(subject_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """Generate and validate published 10-slide decks (History / EVS 2 only by default)."""
    targets = {normalize_std4_subject_key(s) for s in subject_ids} if subject_ids is not None else {"history"}
    counts: dict[str, int] = {}
    for subj in get_std4_subjects():
        if subj.subject_id not in targets:
            counts[subj.subject_id] = 0
            continue
        cnt = 0
        for ch in subj.chapters:
            ensure_chapter_deck(subj.subject_id, ch.chapter_id)
            cnt += 1
        counts[subj.subject_id] = cnt
    return counts


def _compute_student_chapter_state_payload(conn: Any, student_id: str, subject_id: str, chapter_id: str, deck_version: int) -> dict[str, Any]:
    prog_rows = conn.execute(
        """
        SELECT slide_id, slide_number, active_seconds, view_count, first_viewed_at, last_viewed_at
        FROM chapter_slide_progress
        WHERE student_id = ? AND chapter_id = ? AND deck_version = ?
        ORDER BY slide_number ASC
        """,
        (student_id, chapter_id, deck_version),
    ).fetchall()

    viewed_numbers = sorted({int(r["slide_number"]) for r in prog_rows if 1 <= int(r["slide_number"]) <= 10})
    viewed_ids = [f"slide_{n:02d}" for n in viewed_numbers]
    missing_slides = [n for n in range(1, 11) if n not in viewed_numbers]
    active_time_per_slide = {str(r["slide_number"]): int(r["active_seconds"]) for r in prog_rows}

    state_row = conn.execute(
        "SELECT * FROM chapter_learning_state WHERE student_id = ? AND chapter_id = ?",
        (student_id, chapter_id),
    ).fetchone()

    completed = bool(state_row["completed"]) if state_row else False
    quiz_unlocked = len(viewed_numbers) == 10
    slide_pct = len(viewed_numbers) * 9.0
    completion_pct = 100.0 if completed else slide_pct

    return {
        "student_id": student_id,
        "subject_id": subject_id,
        "chapter_id": chapter_id,
        "deck_version": deck_version,
        "viewed_slide_numbers": viewed_numbers,
        "viewed_slide_ids": viewed_ids,
        "viewed_count": len(viewed_numbers),
        "distinct_slides_viewed": len(viewed_numbers),
        "missing_slides": missing_slides,
        "missing_slide_numbers": missing_slides,
        "first_missing_slide": missing_slides[0] if missing_slides else None,
        "last_slide_number": int(state_row["last_slide_number"]) if state_row else 1,
        "last_slide_id": state_row["last_slide_id"] if state_row else "slide_01",
        "active_seconds_per_slide": active_time_per_slide,
        "total_slide_seconds": sum(active_time_per_slide.values()),
        "completion_pct": completion_pct,
        "quiz_unlocked": quiz_unlocked,
        "completed": completed,
        "completed_at": state_row["completed_at"] if state_row else None,
        "last_score": state_row["last_score"] if state_row else None,
        "best_score": state_row["best_score"] if state_row else None,
        "attempt_count": int(state_row["attempt_count"]) if state_row else 0,
        "last_activity_at": state_row["last_activity_at"] if state_row else None,
    }


def get_student_deck_with_progress(student_id: str, subject_id: str, chapter_id: str) -> dict[str, Any]:
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError(f"Chapter '{chapter_id}' not found under subject '{subject_id}'.")

    with get_db_connection() as conn:
        state_row = conn.execute(
            "SELECT pinned_deck_version FROM chapter_learning_state WHERE student_id = ? AND chapter_id = ?",
            (student_id, ch.chapter_id),
        ).fetchone()
        pinned_ver = int(state_row["pinned_deck_version"]) if state_row else None
        existing_deck = conn.execute(
            "SELECT 1 FROM chapter_decks WHERE subject_id = ? AND chapter_id = ? LIMIT 1",
            (ch.subject_id, ch.chapter_id),
        ).fetchone()

    if not existing_deck and ch.subject_id != "history":
        with get_db_connection() as conn:
            progress = _compute_student_chapter_state_payload(conn, student_id, ch.subject_id, ch.chapter_id, 1)
        return {"deck": None, "progress": progress}

    deck = ensure_chapter_deck(ch.subject_id, ch.chapter_id, version=pinned_ver)
    ver = int(deck["version"])

    with get_db_connection() as conn:
        progress = _compute_student_chapter_state_payload(conn, student_id, ch.subject_id, ch.chapter_id, ver)

    return {
        "deck": deck,
        "progress": progress,
    }


def record_slide_view(
    student_id: str,
    subject_id: str,
    chapter_id: str,
    slide_number: int,
    active_seconds_delta: int = 0,
    deck_version: Optional[int] = None,
    client_event_id: Optional[str] = None,
) -> dict[str, Any]:
    if not 1 <= int(slide_number) <= 10:
        raise ValueError("slide_number must be between 1 and 10.")

    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError(f"Chapter '{chapter_id}' not found under subject '{subject_id}'.")

    sub_key = ch.subject_id
    cid = ch.chapter_id
    slide_id = f"slide_{int(slide_number):02d}"
    delta = max(0, min(60, int(active_seconds_delta)))
    now = _utcnow()

    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        state_row = conn.execute(
            "SELECT * FROM chapter_learning_state WHERE student_id = ? AND chapter_id = ?",
            (student_id, cid),
        ).fetchone()

        if state_row:
            ver = int(state_row["pinned_deck_version"])
        elif deck_version is not None:
            ver = int(deck_version)
        else:
            pub = conn.execute(
                "SELECT version FROM chapter_decks WHERE subject_id = ? AND chapter_id = ? AND status = 'published' ORDER BY version DESC LIMIT 1",
                (sub_key, cid),
            ).fetchone()
            ver = int(pub["version"]) if pub else 1

        # Deduplicate repeated concurrent events safely
        is_duplicate = False
        if client_event_id:
            ev_key = f"{student_id}:{cid}:{ver}:{slide_id}:{client_event_id}"
            cur = conn.execute(
                "INSERT OR IGNORE INTO chapter_slide_events (event_key, created_at) VALUES (?, ?)",
                (ev_key, now),
            )
            if cur.rowcount == 0:
                is_duplicate = True

        if not is_duplicate:
            existing_sp = conn.execute(
                """
                SELECT id, active_seconds, view_count
                FROM chapter_slide_progress
                WHERE student_id = ? AND chapter_id = ? AND deck_version = ? AND slide_id = ?
                """,
                (student_id, cid, ver, slide_id),
            ).fetchone()
            if existing_sp:
                conn.execute(
                    """
                    UPDATE chapter_slide_progress
                    SET active_seconds = active_seconds + ?,
                        view_count = view_count + 1,
                        last_viewed_at = ?
                    WHERE id = ?
                    """,
                    (delta, now, existing_sp["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO chapter_slide_progress
                    (student_id, subject_id, chapter_id, deck_version, slide_id, slide_number, active_seconds, view_count, first_viewed_at, last_viewed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (student_id, sub_key, cid, ver, slide_id, int(slide_number), delta, now, now),
                )

            viewed_cnt = conn.execute(
                "SELECT COUNT(DISTINCT slide_number) FROM chapter_slide_progress WHERE student_id = ? AND chapter_id = ? AND deck_version = ?",
                (student_id, cid, ver),
            ).fetchone()[0]
            slide_pct = min(90.0, float(viewed_cnt) * 9.0)
            quiz_unlocked = 1 if viewed_cnt >= 10 else 0

            if state_row:
                is_done = bool(state_row["completed"])
                new_pct = 100.0 if is_done else max(float(state_row["completion_pct"]), slide_pct)
                conn.execute(
                    """
                    UPDATE chapter_learning_state
                    SET last_slide_number = ?,
                        last_slide_id = ?,
                        completion_pct = ?,
                        quiz_unlocked = ?,
                        last_activity_at = ?
                    WHERE state_id = ?
                    """,
                    (int(slide_number), slide_id, new_pct, max(int(state_row["quiz_unlocked"]), quiz_unlocked), now, state_row["state_id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO chapter_learning_state
                    (state_id, student_id, subject_id, chapter_id, pinned_deck_version, last_slide_number, last_slide_id, completion_pct, quiz_unlocked, completed, last_activity_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (f"cls_{uuid.uuid4().hex[:10]}", student_id, sub_key, cid, ver, int(slide_number), slide_id, slide_pct, quiz_unlocked, now),
                )

            # Mirror summary pct into legacy lesson_progress safely (never decrease)
            lp = conn.execute(
                "SELECT progress_id, completion_pct FROM lesson_progress WHERE student_id = ? AND subject_id = ? AND chapter_id = ?",
                (student_id, sub_key, cid),
            ).fetchone()
            viewed_rows = conn.execute(
                "SELECT slide_id FROM chapter_slide_progress WHERE student_id = ? AND chapter_id = ? AND deck_version = ? ORDER BY slide_number",
                (student_id, cid, ver),
            ).fetchall()
            viewed_list = [r["slide_id"] for r in viewed_rows]
            best_lp = max(float(lp["completion_pct"]) if lp else 0.0, 100.0 if (state_row and state_row["completed"]) else slide_pct)
            conn.execute(
                """
                INSERT OR REPLACE INTO lesson_progress
                (progress_id, student_id, subject_id, chapter_id, completion_pct, explored_moments_json, completed_objectives_json, last_stage, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lp["progress_id"] if lp else f"prog_{uuid.uuid4().hex[:10]}",
                    student_id,
                    sub_key,
                    cid,
                    best_lp,
                    json.dumps(viewed_list),
                    json.dumps(viewed_list if quiz_unlocked else []),
                    slide_id,
                    now,
                ),
            )

        conn.commit()
        return _compute_student_chapter_state_payload(conn, student_id, sub_key, cid, ver)
