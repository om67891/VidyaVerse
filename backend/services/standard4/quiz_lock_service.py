"""
Slide-Derived Chapter Quiz Service & Server-Enforced Global Chat Lock.

Rules enforced:
1. Quiz eligibility requires all 10 unique slides viewed for the student's pinned deck version.
   Visiting slide 10 alone never unlocks the quiz.
2. Generates and stores exactly 10 distinct 4-option MCQs strictly from the 10 saved slides
   (never from outside facts or video-only details).
3. Answer keys and explanations remain strictly server-side until submission.
4. While a quiz attempt is active ('in_progress'), ALL chatbot entry points for that student
   are locked on the server across subjects, tabs, sessions, and direct API calls.
5. Submission requires all 10 answers, grades on the server, and atomically + idempotently
   stores score/10, marks chapter Completed · 100%, saves completion timestamp, and unlocks chat.
"""
from __future__ import annotations

import json
import random
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.database.connection import get_db_connection
from backend.services.standard4.catalog_std4 import get_std4_chapter
from backend.services.standard4.deck_service import ensure_chapter_deck


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_candidate_terms(text: str, is_marathi: bool) -> list[str]:
    if is_marathi:
        words = re.findall(r"[\u0900-\u097F]{3,16}", text or "")
        stop = {"आहे", "आहेत", "होता", "होती", "होते", "आणि", "कसे", "काय", "आपण", "याचा", "पाठात", "पान", "वरील", "खालील", "करा", "सांगा", "लिहा", "मध्ये", "सर्व"}
    else:
        words = re.findall(r"[A-Za-z][A-Za-z\-']{3,16}", text or "")
        stop = {
            "this", "that", "with", "from", "they", "were", "have", "what", "when", "where", "which",
            "about", "there", "their", "these", "those", "could", "would", "should", "into", "through",
            "page", "slide", "chapter", "lesson", "read", "look", "textbook", "question", "quiz",
            "recap", "start", "watch", "video", "optional", "below", "ready", "imagine", "remember",
            "closely", "explains", "example", "think", "step", "carefully", "everyday",
        }
    seen: set[str] = set()
    out: list[str] = []
    for w in words:
        wl = w.lower()
        if wl in stop or wl in seen:
            continue
        seen.add(wl)
        out.append(w)
    return out


def _build_deterministic_ten_mcqs(
    subject_id: str,
    chapter_id: str,
    chapter_title: str,
    slides: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build 10 distinct, unambiguous 4-option MCQs derived strictly from the 10 saved slides."""
    is_mr = subject_id == "marathi"
    all_terms: list[str] = []
    for sl in slides:
        all_terms.extend(_extract_candidate_terms(f"{sl.get('title', '')} {sl.get('body', '')}", is_mr))

    fallback_pool = (
        ["निसर्ग", "शाळा", "मित्र", "पुस्तक", "कविता", "चित्र", "पाणी", "झाडे", "सकाळ", "मेहनत", "आनंद", "माती"]
        if is_mr
        else [
            "observation", "community", "measurement", "courage", "tradition", "pattern",
            "fraction", "habitat", "compass", "discovery", "harmony", "respect",
        ]
    )

    questions: list[dict[str, Any]] = []
    used_prompts: set[str] = set()

    for idx, sl in enumerate(slides, 1):
        s_title = str(sl.get("title") or f"Slide {idx}")
        s_body = str(sl.get("body") or "")
        s_pages = sl.get("source_pages") or [1]
        s_id = sl.get("slide_id") or f"slide_{idx:02d}"

        # Pick best factual sentence in this slide
        body_lines = [ln.strip(" •-*") for ln in s_body.splitlines() if ln.strip()]
        factual_line = max(body_lines, key=len) if body_lines else s_title
        sents = re.split(r"(?<=[.!?।॥])\s+", factual_line)
        target_sent = next((s.strip() for s in sents if 22 <= len(s.strip()) <= 200), factual_line[:180])

        terms = _extract_candidate_terms(target_sent, is_mr)
        if not terms:
            terms = _extract_candidate_terms(s_body, is_mr)
        answer_term = max(terms, key=len) if terms else (s_title.split()[-1] if s_title.split() else "lesson")

        # Replace exact word to create crisp cloze or direct comprehension question
        masked = re.sub(r"\b" + re.escape(answer_term) + r"\b", "______", target_sent, count=1)
        if masked == target_sent:
            masked = target_sent.replace(answer_term, "______", 1)

        if masked != target_sent and "______" in masked:
            if is_mr:
                prompt = f"स्लाईड {idx} ({s_title}) नुसार रिकामी जागा भरा:\n“{masked}”"
            else:
                prompt = f"Based on Slide {idx} ({s_title}), choose the missing word:\n“{masked}”"
        else:
            if is_mr:
                prompt = f"स्लाईड {idx} ('{s_title}') मधील मुख्य संकल्पना कोणती आहे?"
            else:
                prompt = f"According to Slide {idx} ({s_title}), which key term belongs to this idea from '{chapter_title}'?"

        # Ensure unique prompt across all 10 questions
        if prompt in used_prompts:
            prompt = f"[Slide {idx}] {prompt}"
        used_prompts.add(prompt)

        # Build 3 distinct plausible distractors that do NOT appear in target_sent
        target_low = target_sent.lower()
        distractors: list[str] = []
        for cand in all_terms + fallback_pool:
            cl = cand.lower()
            if cl == answer_term.lower() or cl in target_low:
                continue
            if cl not in {d.lower() for d in distractors}:
                distractors.append(cand)
            if len(distractors) == 3:
                break
        while len(distractors) < 3:
            extra = f"{'पर्याय' if is_mr else 'Concept'} {len(distractors) + 1}"
            if extra.lower() != answer_term.lower() and extra not in distractors:
                distractors.append(extra)

        options = [answer_term] + distractors[:3]
        rng = random.Random(f"{chapter_id}_q{idx}_{answer_term}")
        rng.shuffle(options)
        correct_idx = options.index(answer_term)

        if is_mr:
            explanation = f"स्लाईड {idx} (पान {', '.join(str(p) for p in s_pages)}) नुसार अचूक उत्तर '{answer_term}' आहे: {target_sent}"
        else:
            explanation = f"From Slide {idx} (page {', '.join(str(p) for p in s_pages)}): '{answer_term}' completes the idea — {target_sent}"

        questions.append(
            {
                "question_id": f"{chapter_id}_q{idx:02d}",
                "question_number": idx,
                "slide_number": idx,
                "slide_id": s_id,
                "source_pages": s_pages,
                "prompt": prompt,
                "options": options,
                "correct_index": correct_idx,
                "explanation": explanation,
            }
        )
    return questions


def validate_quiz_questions(questions: list[dict[str, Any]]) -> None:
    if len(questions) != 10:
        raise ValueError(f"Quiz must contain exactly 10 questions, got {len(questions)}.")
    seen_prompts: set[str] = set()
    for i, q in enumerate(questions, 1):
        prompt = str(q.get("prompt") or "").strip()
        if not prompt or prompt in seen_prompts:
            raise ValueError(f"Question {i} has empty or duplicate prompt.")
        seen_prompts.add(prompt)
        opts = q.get("options") or []
        if len(opts) != 4 or len({str(o).strip().lower() for o in opts if str(o).strip()}) != 4:
            raise ValueError(f"Question {i} must have 4 distinct non-empty options.")
        ci = q.get("correct_index")
        if not isinstance(ci, int) or not (0 <= ci < 4):
            raise ValueError(f"Question {i} has invalid correct_index {ci}.")
        if not str(q.get("explanation") or "").strip():
            raise ValueError(f"Question {i} missing explanation.")
        sn = int(q.get("slide_number") or 0)
        if not (1 <= sn <= 10):
            raise ValueError(f"Question {i} has invalid slide_number {sn}.")


def get_or_create_chapter_quiz(
    subject_id: str,
    chapter_id: str,
    deck_version: Optional[int] = None,
    use_ai: bool = False,
) -> dict[str, Any]:
    deck = ensure_chapter_deck(subject_id, chapter_id, version=deck_version)
    sub_key = deck["subject_id"]
    cid = deck["chapter_id"]
    ver = int(deck["version"])

    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM chapter_quizzes WHERE subject_id = ? AND chapter_id = ? AND deck_version = ?",
            (sub_key, cid, ver),
        ).fetchone()
        if row:
            d = dict(row)
            d["questions"] = json.loads(d.pop("questions_json"))
            return d

    slides = deck["slides"]
    questions = None
    if use_ai:
        # Attempt AI generation strictly from the 10 saved slide texts with validation & 1x retry
        try:
            from backend.services.models.gateway import get_model_gateway
            gw = get_model_gateway()
            if gw.configured():
                slide_summary = "\n".join(
                    f"Slide {s['slide_number']} ({s['title']}): {s['body'][:240]}" for s in slides
                )
                for _ in range(2):
                    prompt = [
                        {
                            "role": "system",
                            "content": (
                                "Create exactly 10 distinct 4-option MCQs for Class 4 students (ages 9-10) using ONLY the 10 slides below. "
                                "Return JSON: {\"questions\":[{\"question_number\":1,\"slide_number\":1,\"prompt\":\"...\",\"options\":[\"a\",\"b\",\"c\",\"d\"],\"correct_index\":0,\"explanation\":\"...\"}]}"
                            ),
                        },
                        {"role": "user", "content": slide_summary},
                    ]
                    resp = gw.generate(prompt, tier="standard", temperature=0.2, max_tokens=1600, is_demo_manual=True)
                    raw = json.loads(re.sub(r"^\x60{3}(?:json)?|\x60{3}$", "", resp.content.strip()))
                    cand = raw.get("questions") if isinstance(raw, dict) else None
                    if isinstance(cand, list) and len(cand) == 10:
                        for idx, q in enumerate(cand, 1):
                            sn = int(q.get("slide_number") or idx)
                            sn = max(1, min(10, sn))
                            q["question_id"] = f"{cid}_q{idx:02d}"
                            q["slide_number"] = sn
                            q["slide_id"] = f"slide_{sn:02d}"
                            q["source_pages"] = slides[sn - 1].get("source_pages", [1])
                        validate_quiz_questions(cand)
                        questions = cand
                        break
        except Exception:
            questions = None

    if questions is None:
        questions = _build_deterministic_ten_mcqs(sub_key, cid, deck["title"], slides)
        validate_quiz_questions(questions)

    quiz_id = f"cquiz_{sub_key}_{cid}_v{ver}"
    now = _utcnow()
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO chapter_quizzes (quiz_id, subject_id, chapter_id, deck_version, questions_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (quiz_id, sub_key, cid, ver, json.dumps(questions, ensure_ascii=False), now),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM chapter_quizzes WHERE subject_id = ? AND chapter_id = ? AND deck_version = ?",
            (sub_key, cid, ver),
        ).fetchone()
    d = dict(row)
    d["questions"] = json.loads(d.pop("questions_json"))
    return d


def generate_all_std4_quizzes(subject_ids: Optional[list[str]] = None) -> dict[str, int]:
    from backend.services.standard4.catalog_std4 import get_std4_subjects, normalize_std4_subject_key

    targets = {normalize_std4_subject_key(s) for s in subject_ids} if subject_ids is not None else {"history"}
    counts: dict[str, int] = {}
    for subj in get_std4_subjects():
        if subj.subject_id not in targets:
            counts[subj.subject_id] = 0
            continue
        cnt = 0
        for ch in subj.chapters:
            get_or_create_chapter_quiz(subj.subject_id, ch.chapter_id)
            cnt += 1
        counts[subj.subject_id] = cnt
    return counts


def get_active_quiz_lock(student_id: str) -> Optional[dict[str, Any]]:
    """Return active quiz lock details if this student has any in-progress chapter quiz."""
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT attempt_id, subject_id, chapter_id, deck_version, started_at
            FROM chapter_quiz_attempts
            WHERE student_id = ? AND status = 'in_progress'
            ORDER BY started_at DESC
            LIMIT 1
            """,
            (student_id,),
        ).fetchone()
    if not row:
        return None
    ch = get_std4_chapter(row["chapter_id"], row["subject_id"])
    title = ch.title if ch else row["chapter_id"]
    return {
        "locked": True,
        "attempt_id": row["attempt_id"],
        "subject_id": row["subject_id"],
        "chapter_id": row["chapter_id"],
        "chapter_title": title,
        "deck_version": int(row["deck_version"]),
        "started_at": row["started_at"],
        "resume_url": f"/subjects/{row['subject_id']}/chapters/{row['chapter_id']}?quiz=active",
        "message": "Finish your quiz to use chat again",
    }


def _strip_private_quiz_fields(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "question_id": q["question_id"],
            "question_number": q["question_number"],
            "slide_number": q["slide_number"],
            "slide_id": q["slide_id"],
            "source_pages": q.get("source_pages", []),
            "prompt": q["prompt"],
            "options": q["options"],
        }
        for q in questions
    ]


def start_or_resume_quiz_attempt(student_id: str, subject_id: str, chapter_id: str) -> dict[str, Any]:
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError("Chapter not found.")
    sub_key = ch.subject_id
    cid = ch.chapter_id

    with get_db_connection() as conn:
        # Check if there is already an active attempt for THIS chapter -> resume it seamlessly
        existing = conn.execute(
            """
            SELECT * FROM chapter_quiz_attempts
            WHERE student_id = ? AND chapter_id = ? AND status = 'in_progress'
            ORDER BY started_at DESC LIMIT 1
            """,
            (student_id, cid),
        ).fetchone()
        if existing:
            qs = json.loads(existing["questions_snapshot_json"])
            ans = json.loads(existing["answers_json"] or "{}")
            return {
                "attempt_id": existing["attempt_id"],
                "subject_id": existing["subject_id"],
                "chapter_id": existing["chapter_id"],
                "deck_version": int(existing["deck_version"]),
                "status": "in_progress",
                "resumed": True,
                "questions": _strip_private_quiz_fields(qs),
                "answers": ans,
                "started_at": existing["started_at"],
            }

        # Check if student has an active attempt on ANOTHER chapter -> require finishing that quiz first
        other_active = conn.execute(
            "SELECT attempt_id, subject_id, chapter_id FROM chapter_quiz_attempts WHERE student_id = ? AND status = 'in_progress' LIMIT 1",
            (student_id,),
        ).fetchone()
        if other_active:
            raise PermissionError(
                f"You already have an active quiz in {other_active['subject_id']} ({other_active['chapter_id']}). Finish that quiz first."
            )

        from backend.services.standard4.reader import chapters,progress,questions as reader_questions,revision
        story=chapters().get(cid)
        if story:
            state=progress(conn,student_id,story)
            if not state["unlocked"] or not state["reviewed"]:
                raise PermissionError("Finish the lesson and wait for teacher review.")
            pinned_ver=1
        else:
            # Verify server-owned eligibility: all 10 distinct slides viewed on pinned version
            state = conn.execute(
                "SELECT pinned_deck_version FROM chapter_learning_state WHERE student_id = ? AND chapter_id = ?",
                (student_id, cid),
            ).fetchone()
            pinned_ver = int(state["pinned_deck_version"]) if state else 1
            viewed_rows = conn.execute(
                "SELECT DISTINCT slide_number FROM chapter_slide_progress WHERE student_id = ? AND chapter_id = ? AND deck_version = ?",
                (student_id, cid, pinned_ver),
            ).fetchall()
            viewed_nums = {int(r[0]) for r in viewed_rows if 1 <= int(r[0]) <= 10}
            missing = [n for n in range(1, 11) if n not in viewed_nums]
            if missing:
                raise PermissionError(
                    f"View all 10 slides before starting the quiz. Missing slides: {', '.join(str(x) for x in missing)}."
                )


    if story:
        quiz={"deck_version":pinned_ver,"quiz_id":"story_"+cid+"_"+revision(story)}
        questions=reader_questions(story)
    else:
        quiz=get_or_create_chapter_quiz(sub_key,cid,deck_version=pinned_ver)
        questions=quiz["questions"]
    validate_quiz_questions(questions)

    att_id = f"cqa_{uuid.uuid4().hex[:12]}"
    now = _utcnow()
    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM chapter_quiz_attempts WHERE student_id=? AND status='in_progress'",(student_id,)).fetchone():
            raise PermissionError("An attempt is already active. Resume it.")
        conn.execute(
            """
            INSERT INTO chapter_quiz_attempts
            (attempt_id, student_id, subject_id, chapter_id, deck_version, quiz_id, questions_snapshot_json, answers_json, status, max_score, started_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, '{}', 'in_progress', 10.0, ?)
            """,
            (att_id, student_id, sub_key, cid, int(quiz["deck_version"]), quiz["quiz_id"], json.dumps(questions, ensure_ascii=False), now),
        )
        conn.commit()

    return {
        "attempt_id": att_id,
        "subject_id": sub_key,
        "chapter_id": cid,
        "deck_version": int(quiz["deck_version"]),
        "status": "in_progress",
        "resumed": False,
        "questions": _strip_private_quiz_fields(questions),
        "answers": {},
        "started_at": now,
    }


def save_quiz_answer(student_id: str, attempt_id: str, question_index: int, selected_index: int) -> dict[str, Any]:
    if not (0 <= int(question_index) < 10) or not (0 <= int(selected_index) < 4):
        raise ValueError("Invalid question or option index.")
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT attempt_id, status, answers_json FROM chapter_quiz_attempts WHERE attempt_id = ? AND student_id = ?",
            (attempt_id, student_id),
        ).fetchone()
        if not row:
            raise ValueError("Quiz attempt not found.")
        if row["status"] != "in_progress":
            raise PermissionError("This quiz attempt has already been submitted.")
        answers = json.loads(row["answers_json"] or "{}")
        answers[str(int(question_index))] = int(selected_index)
        conn.execute(
            "UPDATE chapter_quiz_attempts SET answers_json = ? WHERE attempt_id = ?",
            (json.dumps(answers), attempt_id),
        )
        conn.commit()
    return {"attempt_id": attempt_id, "answers": answers, "answered_count": len(answers)}


def _build_graded_result(row: Any) -> dict[str, Any]:
    questions = json.loads(row["questions_snapshot_json"])
    answers = json.loads(row["answers_json"] or "{}")
    review = []
    for idx, q in enumerate(questions):
        sel = answers.get(str(idx))
        ci = int(q["correct_index"])
        ok = sel is not None and int(sel) == ci
        review.append(
            {
                "question_id": q["question_id"],
                "question_number": q["question_number"],
                "slide_number": q["slide_number"],
                "source_pages": q.get("source_pages", []),
                "prompt": q["prompt"],
                "options": q["options"],
                "selected_index": int(sel) if sel is not None else None,
                "correct_index": ci,
                "is_correct": ok,
                "explanation": q["explanation"],
            }
        )
    return {
        "attempt_id": row["attempt_id"],
        "subject_id": row["subject_id"],
        "chapter_id": row["chapter_id"],
        "deck_version": int(row["deck_version"]),
        "status": "submitted",
        "score": int(round(float(row["score"] or 0))),
        "max_score": 10,
        "completion_pct": 100.0,
        "completed": True,
        "submitted_at": row["submitted_at"],
        "chat_unlocked": True,
        "review": review,
    }


def submit_quiz_attempt(
    student_id: str,
    attempt_id: str,
    answers: Optional[dict[str, int]] = None,
    idempotency_key: Optional[str] = None,
) -> dict[str, Any]:
    now = _utcnow()
    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM chapter_quiz_attempts WHERE attempt_id = ? AND student_id = ?",
            (attempt_id, student_id),
        ).fetchone()
        if not row:
            raise ValueError("Quiz attempt not found.")

        # Idempotent retry handling: return exact saved grade without incrementing attempts or duplicating score
        if row["status"] == "submitted":
            conn.commit()
            return _build_graded_result(row)

        if idempotency_key:
            dup = conn.execute(
                "SELECT * FROM chapter_quiz_attempts WHERE student_id = ? AND submit_idempotency_key = ? AND status = 'submitted'",
                (student_id, idempotency_key),
            ).fetchone()
            if dup:
                conn.commit()
                return _build_graded_result(dup)

        saved_answers = json.loads(row["answers_json"] or "{}")
        if answers:
            for k, v in answers.items():
                saved_answers[str(k)] = int(v)

        # Require all 10 answers
        for i in range(10):
            if str(i) not in saved_answers or not (0 <= int(saved_answers[str(i)]) < 4):
                raise ValueError(f"Please answer all 10 questions before submitting (missing question {i + 1}).")

        questions = json.loads(row["questions_snapshot_json"])
        score = 0
        for idx, q in enumerate(questions):
            if int(saved_answers[str(idx)]) == int(q["correct_index"]):
                score += 1

        conn.execute(
            """
            UPDATE chapter_quiz_attempts
            SET answers_json = ?, status = 'submitted', score = ?, max_score = 10.0,
                submit_idempotency_key = ?, submitted_at = ?
            WHERE attempt_id = ?
            """,
            (json.dumps(saved_answers), float(score), idempotency_key, now, attempt_id),
        )

        # Atomically update chapter_learning_state to 100% Completed (preserving original completed_at if revisiting)
        st = conn.execute(
            "SELECT * FROM chapter_learning_state WHERE student_id = ? AND chapter_id = ?",
            (student_id, row["chapter_id"]),
        ).fetchone()
        if st:
            best_sc = max(float(st["best_score"] or 0.0), float(score))
            comp_at = st["completed_at"] or now
            conn.execute(
                """
                UPDATE chapter_learning_state
                SET completion_pct = 100.0,
                    quiz_unlocked = 1,
                    completed = 1,
                    completed_at = ?,
                    last_score = ?,
                    best_score = ?,
                    attempt_count = attempt_count + 1,
                    last_activity_at = ?
                WHERE state_id = ?
                """,
                (comp_at, float(score), best_sc, now, st["state_id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO chapter_learning_state
                (state_id, student_id, subject_id, chapter_id, pinned_deck_version, last_slide_number, last_slide_id,
                 completion_pct, quiz_unlocked, completed, completed_at, last_score, best_score, attempt_count, last_activity_at)
                VALUES (?, ?, ?, ?, ?, 10, 'slide_10', 100.0, 1, 1, ?, ?, ?, 1, ?)
                """,
                (f"cls_{uuid.uuid4().hex[:10]}", student_id, row["subject_id"], row["chapter_id"], int(row["deck_version"]), now, float(score), float(score), now),
            )

        # Mirror 100% completion to legacy lesson_progress
        lp = conn.execute(
            "SELECT progress_id, explored_moments_json FROM lesson_progress WHERE student_id = ? AND subject_id = ? AND chapter_id = ?",
            (student_id, row["subject_id"], row["chapter_id"]),
        ).fetchone()
        all_slides = json.dumps([f"slide_{n:02d}" for n in range(1, 11)])
        conn.execute(
            """
            INSERT OR REPLACE INTO lesson_progress
            (progress_id, student_id, subject_id, chapter_id, completion_pct, explored_moments_json, completed_objectives_json, last_stage, updated_at)
            VALUES (?, ?, ?, ?, 100.0, ?, ?, 'quiz_completed', ?)
            """,
            (
                lp["progress_id"] if lp else f"prog_{uuid.uuid4().hex[:10]}",
                student_id,
                row["subject_id"],
                row["chapter_id"],
                lp["explored_moments_json"] if lp else all_slides,
                all_slides,
                now,
            ),
        )
        conn.commit()
        updated_row = conn.execute("SELECT * FROM chapter_quiz_attempts WHERE attempt_id = ?", (attempt_id,)).fetchone()

    return _build_graded_result(updated_row)
