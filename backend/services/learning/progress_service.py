"""Unified student learning progress, mastery tracking, flashcards/spaced review, and dashboard summary."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from backend.database.connection import get_db_connection
from backend.services.catalog import canonical_subject_id_for_api, get_all_subjects


def record_lesson_progress(
    student_id: str,
    subject_id: str,
    chapter_id: str,
    completion_pct: float,
    explored_moments: list[str] | None = None,
    completed_objectives: list[str] | None = None,
    last_stage: str = "",
) -> dict[str, Any]:
    api_sub = canonical_subject_id_for_api(subject_id)
    now = datetime.now(timezone.utc).isoformat()
    pct = max(0.0, min(100.0, float(completion_pct)))
    with get_db_connection() as conn:
        existing = conn.execute(
            "SELECT progress_id, completion_pct FROM lesson_progress WHERE student_id = ? AND subject_id = ? AND chapter_id = ?",
            (student_id, api_sub, chapter_id),
        ).fetchone()
        pid = existing["progress_id"] if existing else f"prog_{uuid.uuid4().hex[:10]}"
        best_pct = max(float(existing["completion_pct"]) if existing else 0.0, pct)
        conn.execute(
            """
            INSERT OR REPLACE INTO lesson_progress
            (progress_id, student_id, subject_id, chapter_id, completion_pct, explored_moments_json, completed_objectives_json, last_stage, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                student_id,
                api_sub,
                chapter_id,
                best_pct,
                json.dumps(explored_moments or [], ensure_ascii=False),
                json.dumps(completed_objectives or [], ensure_ascii=False),
                last_stage,
                now,
            ),
        )
        conn.commit()
    return {"progress_id": pid, "subject_id": api_sub, "chapter_id": chapter_id, "completion_pct": best_pct}


def record_practice_attempt(
    student_id: str,
    subject_id: str,
    chapter_id: Optional[str],
    topic: str,
    question_text: str,
    student_answer: str,
    is_correct: bool,
    score: float,
    feedback: str = "",
) -> dict[str, Any]:
    api_sub = canonical_subject_id_for_api(subject_id)
    now = datetime.now(timezone.utc).isoformat()
    aid = f"att_{uuid.uuid4().hex[:10]}"
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO practice_attempts
            (attempt_id, student_id, subject_id, chapter_id, topic, question_text, student_answer, is_correct, score, feedback, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (aid, student_id, api_sub, chapter_id, topic, question_text, student_answer, 1 if is_correct else 0, score, feedback, now),
        )
        # Update objective mastery rolling average cleanly
        row = conn.execute(
            "SELECT id, mastery_score, attempts_count, correct_count FROM objective_mastery WHERE student_id = ? AND subject_id = ? AND COALESCE(chapter_id,'') = ? AND COALESCE(topic_id,'') = ?",
            (student_id, api_sub, chapter_id or "", topic),
        ).fetchone()
        if row:
            n_att = row["attempts_count"] + 1
            n_cor = row["correct_count"] + (1 if is_correct else 0)
            new_m = round((row["mastery_score"] * row["attempts_count"] + score) / n_att, 3)
            conn.execute(
                "UPDATE objective_mastery SET mastery_score = ?, attempts_count = ?, correct_count = ?, last_practiced_at = ? WHERE id = ?",
                (new_m, n_att, n_cor, now, row["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO objective_mastery (student_id, subject_id, chapter_id, topic_id, mastery_score, attempts_count, correct_count, last_practiced_at)
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (student_id, api_sub, chapter_id, topic, score, 1 if is_correct else 0, now),
            )
        conn.commit()
    return {"attempt_id": aid, "is_correct": is_correct, "score": score}


def add_or_review_flashcard(
    student_id: str,
    subject_id: str,
    term: str,
    definition: str,
    chapter_id: Optional[str] = None,
    quality: Optional[int] = None,
    card_id: Optional[str] = None,
) -> dict[str, Any]:
    api_sub = canonical_subject_id_for_api(subject_id)
    now_dt = datetime.now(timezone.utc)
    with get_db_connection() as conn:
        if card_id and quality is not None:
            row = conn.execute(
                "SELECT * FROM flashcard_items WHERE card_id = ? AND student_id = ?",
                (card_id, student_id),
            ).fetchone()
            if not row:
                raise ValueError("Flashcard not found.")
            ease = float(row["ease_factor"])
            interval = int(row["interval_days"])
            if quality >= 3:
                interval = 1 if interval <= 1 else max(2, round(interval * ease))
                ease = max(1.3, ease + (0.1 - (5 - quality) * 0.08))
            else:
                interval = 1
                ease = max(1.3, ease - 0.2)
            next_rev = (now_dt + timedelta(days=interval)).isoformat()
            conn.execute(
                "UPDATE flashcard_items SET ease_factor = ?, interval_days = ?, next_review_at = ? WHERE card_id = ?",
                (ease, interval, next_rev, card_id),
            )
            conn.commit()
            return {"card_id": card_id, "interval_days": interval, "next_review_at": next_rev}

        cid = f"fc_{uuid.uuid4().hex[:10]}"
        conn.execute(
            """
            INSERT INTO flashcard_items (card_id, student_id, subject_id, chapter_id, term, definition, ease_factor, interval_days, next_review_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 2.5, 1, ?, ?)
            """,
            (cid, student_id, api_sub, chapter_id, term.strip(), definition.strip(), now_dt.isoformat(), now_dt.isoformat()),
        )
        conn.commit()
    return {"card_id": cid, "subject_id": api_sub, "term": term.strip(), "definition": definition.strip()}


def get_student_dashboard_summary(student_id: str) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        recent_convs = conn.execute(
            """
            SELECT conversation_id, subject_id, chapter_id, chat_scope, persona_id, title, updated_at
            FROM conversations
            WHERE user_id = ? AND COALESCE(is_deleted, 0) = 0
            ORDER BY updated_at DESC LIMIT 8
            """,
            (student_id,),
        ).fetchall()

        progress_rows = conn.execute(
            "SELECT subject_id, chapter_id, completion_pct, updated_at FROM lesson_progress WHERE student_id = ? ORDER BY updated_at DESC",
            (student_id,),
        ).fetchall()

        mastery_rows = conn.execute(
            "SELECT subject_id, chapter_id, topic_id, mastery_score, attempts_count, correct_count FROM objective_mastery WHERE student_id = ? ORDER BY mastery_score ASC",
            (student_id,),
        ).fetchall()

        due_cards = conn.execute(
            "SELECT card_id, subject_id, chapter_id, term, definition, next_review_at FROM flashcard_items WHERE student_id = ? AND next_review_at <= ? ORDER BY next_review_at ASC LIMIT 12",
            (student_id, now_iso),
        ).fetchall()

        feedback_rows = conn.execute(
            """
            SELECT tf.feedback_id, tf.subject_id, tf.message, tf.recommended_action_json, tf.acknowledged, tf.created_at, u.display_name AS faculty_name
            FROM teacher_feedback tf
            JOIN users u ON u.user_id = tf.faculty_id
            JOIN classrooms fc ON fc.classroom_id = tf.classroom_id
            JOIN classroom_enrollments fe ON fe.classroom_id = fc.classroom_id AND fe.student_id = tf.student_id
            WHERE tf.student_id = ? AND fc.is_active = 1
              AND fc.standard = (SELECT standard FROM users WHERE user_id = tf.student_id)
            ORDER BY tf.created_at DESC LIMIT 10
            """,
            (student_id,),
        ).fetchall()

        announcements = conn.execute(
            """
            SELECT a.announcement_id, a.title, a.body, a.created_at, c.name AS classroom_name
            FROM announcements a
            JOIN classrooms c ON c.classroom_id = a.classroom_id
            JOIN classroom_enrollments ce ON ce.classroom_id = a.classroom_id
            WHERE ce.student_id = ? AND c.is_active = 1
              AND c.standard = (SELECT standard FROM users WHERE user_id = ce.student_id)
            ORDER BY a.created_at DESC LIMIT 10
            """,
            (student_id,),
        ).fetchall()

        assigned_assessments = conn.execute(
            """
            SELECT ass.assessment_id, ass.title, ass.kind, ass.subject_id, ass.total_marks, ass.duration_minutes, ass.due_at,
                   att.attempt_id, att.status AS attempt_status, CASE WHEN att.status='released' THEN att.final_score END AS final_score
            FROM assessments ass
            JOIN classroom_enrollments ce ON ce.classroom_id = ass.classroom_id
            LEFT JOIN assessment_attempts att ON att.assessment_id = ass.assessment_id AND att.student_id = ?
            WHERE ce.student_id = ? AND ass.status = 'published' AND ass.standard = (SELECT standard FROM users WHERE user_id = ce.student_id)
            ORDER BY ass.created_at DESC LIMIT 12
            """,
            (student_id, student_id),
        ).fetchall()

        learning_rows = conn.execute(
            """
            SELECT subject_id, chapter_id, completion_pct, quiz_unlocked, completed, last_score, attempt_count, last_slide_number, last_activity_at
            FROM chapter_learning_state
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchall()

    state_map = {r["chapter_id"]: dict(r) for r in learning_rows}
    subjects_payload = []
    for s in get_all_subjects():
        total_ch = len(s.chapters)
        indexed_ch = sum(1 for c in s.chapters if c.indexed)
        completed_ch = sum(1 for c in s.chapters if state_map.get(c.chapter_id, {}).get("completed"))
        avg_pct = round(
            sum(float(state_map.get(c.chapter_id, {}).get("completion_pct", 0.0)) for c in s.chapters) / total_ch,
            1,
        ) if total_ch else 0.0
        subjects_payload.append(
            {
                "subject_id": s.subject_id,
                "name": s.name,
                "cover_image": s.cover_image,
                "standard": s.standard,
                "textbook_title": s.textbook_title,
                "chapters_count": total_ch,
                "indexed_chapters": indexed_ch,
                "completed_chapters": completed_ch,
                "overall_pct": avg_pct,
                "readiness_status": "ready" if total_ch and indexed_ch == total_ch else ("partial" if indexed_ch > 0 else "not_indexed"),
            }
        )

    return {
        "subjects": subjects_payload,
        "recent_conversations": [dict(r) for r in recent_convs],
        "lesson_progress": [dict(r) for r in progress_rows],
        "objective_mastery": [dict(r) for r in mastery_rows],
        "revision_due_cards": [dict(r) for r in due_cards],
        "teacher_feedback": [dict(r) for r in feedback_rows],
        "announcements": [dict(r) for r in announcements],
        "assigned_assessments": [dict(r) for r in assigned_assessments],
    }
