"""Migration 002: Idempotent prototype demo accounts (student / faculty) & realistic synthetic demo data."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from argon2 import PasswordHasher

from backend.config import settings

VERSION = 2
NAME = "002_prototype_demo_seed"

_PH = PasswordHasher()


def upgrade(conn: sqlite3.Connection) -> None:
    if not settings.is_demo_mode:
        return

    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat()

    # 1. Predefined Prototype Demo Accounts (idempotent)
    demo_users = [
        ("usr_demo_student", "student", "Demo Student (Std X)", "student", "Student@123", 10, "maharashtra_ssc", "en"),
        ("usr_demo_faculty", "faculty", "Demo Faculty (Prof. Joshi)", "faculty", "Faculty@123", None, "maharashtra_ssc", "en"),
    ]
    for uid, uname, dname, role, raw_pw, std, board, lang in demo_users:
        exists = conn.execute("SELECT 1 FROM users WHERE user_id = ? OR lower(username) = ?", (uid, uname)).fetchone()
        if not exists:
            conn.execute(
                """
                INSERT INTO users (user_id, school_id, username, display_name, role, password_hash, standard, board_id, preferred_language, is_admin, is_active, created_by, created_at, updated_at)
                VALUES (?, 'school_default', ?, ?, ?, ?, ?, ?, ?, 0, 1, 'demo_seed', ?, ?)
                """,
                (uid, uname, dname, role, _PH.hash(raw_pw), std, board, lang, now, now),
            )

    # 2. Demo Classroom & Assignments/Enrollments
    conn.execute(
        "INSERT OR IGNORE INTO classrooms (classroom_id, school_id, name, board_id, standard, section, created_at) VALUES (?, 'school_default', ?, 'maharashtra_ssc', 10, 'Demo', ?)",
        ("cls_demo_std10", "[Demo] Class 10 Integrated Batch", now),
    )
    for eid, cid in [("enr_demo_10", "cls_demo_std10"), ("enr_demo_4h", "cls_std4_hist"), ("enr_demo_5e", "cls_std5_evs"), ("enr_demo_10a", "cls_std10_a")]:
        conn.execute(
            "INSERT OR IGNORE INTO classroom_enrollments (enrollment_id, classroom_id, student_id, roll_number, enrolled_at) VALUES (?, ?, 'usr_demo_student', 'D01', ?)",
            (eid, cid, now),
        )
    for aid, cid in [("asg_demo_10", "cls_demo_std10"), ("asg_demo_4h", "cls_std4_hist"), ("asg_demo_5e", "cls_std5_evs"), ("asg_demo_10a", "cls_std10_a")]:
        conn.execute(
            "INSERT OR IGNORE INTO faculty_assignments (assignment_id, classroom_id, faculty_id, subject_id, assigned_at) VALUES (?, ?, 'usr_demo_faculty', NULL, ?)",
            (aid, cid, now),
        )

    # 3. Sample Question Bank Items & Published Demo Assessments
    qb_items = [
        (
            "qb_demo_math_1",
            "mathematics",
            "mathematics_chapter_02",
            "mcq",
            "easy",
            2,
            "[Demo] In a right-angled triangle with legs 3 cm and 4 cm, what is the hypotenuse?",
            json.dumps(["5 cm", "7 cm", "12 cm"]),
            json.dumps({"correct_index": 0}),
            json.dumps({}),
        ),
        (
            "qb_demo_math_2",
            "mathematics",
            "mathematics_chapter_02",
            "numeric",
            "medium",
            3,
            "[Demo] Find the missing leg (in cm) if the hypotenuse is 13 cm and one leg is 5 cm.",
            json.dumps([]),
            json.dumps({"expected_value": 12, "tolerance": 0.01}),
            json.dumps({}),
        ),
        (
            "qb_demo_hist_1",
            "history",
            "history_chapter_06",
            "mcq",
            "easy",
            5,
            "[Demo] Where did young Shivaji Maharaj and his Mavala companions take the Oath of Swaraj?",
            json.dumps(["Raireshwar Temple", "Raigad Fort", "Pratapgad"]),
            json.dumps({"correct_index": 0}),
            json.dumps({}),
        ),
        (
            "qb_demo_hist_2",
            "history",
            "history_chapter_03",
            "short_answer",
            "medium",
            5,
            "[Demo] Name Rajmata Jijamata's two sons and explain how they are related to Chhatrapati Sambhaji Maharaj.",
            json.dumps([]),
            json.dumps({}),
            json.dumps({"keywords": ["Shivaji", "Sambhaji", "brother", "son"]}),
        ),
    ]
    for qid, sub, chap, qtype, diff, marks, prompt, opts, akey, rub in qb_items:
        conn.execute(
            """
            INSERT OR IGNORE INTO question_bank_items
            (question_id, school_id, created_by, board_id, standard, subject_id, chapter_id, question_type, difficulty, marks, prompt_text, options_json, answer_key_json, rubric_json, status, created_at)
            VALUES (?, 'school_default', 'usr_demo_faculty', 'maharashtra_ssc', 10, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?)
            """,
            (qid, sub, chap, qtype, diff, marks, prompt, opts, akey, rub, now),
        )

    # Published assessment ready for student to take
    snap_math = [
        {"question_id": "qb_demo_math_1", "position": 1, "question_type": "mcq", "difficulty": "easy", "marks": 2, "prompt_text": "[Demo] In a right-angled triangle with legs 3 cm and 4 cm, what is the hypotenuse?", "options": ["5 cm", "7 cm", "12 cm"], "answer_key": {"correct_index": 0}, "rubric": {}},
        {"question_id": "qb_demo_math_2", "position": 2, "question_type": "numeric", "difficulty": "medium", "marks": 3, "prompt_text": "[Demo] Find the missing leg (in cm) if the hypotenuse is 13 cm and one leg is 5 cm.", "options": [], "answer_key": {"expected_value": 12, "tolerance": 0.01}, "rubric": {}},
    ]
    conn.execute(
        """
        INSERT OR IGNORE INTO assessments (assessment_id, classroom_id, faculty_id, title, kind, subject_id, chapter_id, board_id, standard, duration_minutes, total_marks, published_version_id, status, created_at)
        VALUES ('ass_demo_math_ch2', 'cls_demo_std10', 'usr_demo_faculty', '[Demo] Std X Pythagoras Practice Test', 'chapter_quiz', 'mathematics', 'mathematics_chapter_02', 'maharashtra_ssc', 10, 20, 5, 'ver_demo_math_1', 'published', ?)
        """,
        (now,),
    )
    conn.execute(
        "INSERT OR IGNORE INTO assessment_versions (version_id, assessment_id, version_number, questions_snapshot_json, published_at) VALUES ('ver_demo_math_1', 'ass_demo_math_ch2', 1, ?, ?)",
        (json.dumps(snap_math), now),
    )

    # Completed & released sample assessment for analytics/dashboard demo
    snap_hist = [
        {"question_id": "qb_demo_hist_1", "position": 1, "question_type": "mcq", "difficulty": "easy", "marks": 5, "prompt_text": "[Demo] Where did young Shivaji Maharaj take the Oath of Swaraj?", "options": ["Raireshwar Temple", "Raigad Fort", "Pratapgad"], "answer_key": {"correct_index": 0}, "rubric": {}},
        {"question_id": "qb_demo_hist_2", "position": 2, "question_type": "short_answer", "difficulty": "medium", "marks": 5, "prompt_text": "[Demo] Name Jijamata's two sons.", "options": [], "answer_key": {}, "rubric": {"keywords": ["Shivaji", "Sambhaji"]}},
    ]
    conn.execute(
        """
        INSERT OR IGNORE INTO assessments (assessment_id, classroom_id, faculty_id, title, kind, subject_id, chapter_id, board_id, standard, duration_minutes, total_marks, published_version_id, status, created_at)
        VALUES ('ass_demo_hist_ch6', 'cls_demo_std10', 'usr_demo_faculty', '[Demo] Swaraj Foundations Quiz', 'chapter_quiz', 'history', 'history_chapter_06', 'maharashtra_ssc', 4, 15, 10, 'ver_demo_hist_1', 'published', ?)
        """,
        (now,),
    )
    conn.execute(
        "INSERT OR IGNORE INTO assessment_versions (version_id, assessment_id, version_number, questions_snapshot_json, published_at) VALUES ('ver_demo_hist_1', 'ass_demo_hist_ch6', 1, ?, ?)",
        (json.dumps(snap_hist), now),
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO assessment_attempts (attempt_id, assessment_id, version_id, student_id, started_at, server_deadline_at, submitted_at, status, auto_score, manual_score, final_score, max_score, released_by, released_at)
        VALUES ('aat_demo_hist_1', 'ass_demo_hist_ch6', 'ver_demo_hist_1', 'usr_demo_student', ?, ?, ?, 'released', 5.0, 3.0, 8.0, 10.0, 'usr_demo_faculty', ?)
        """,
        (now, (now_dt + timedelta(minutes=15)).isoformat(), now, now),
    )

    # 4. Demo Progress, Flashcards, Announcement & Feedback
    conn.execute(
        "INSERT OR IGNORE INTO lesson_progress (progress_id, student_id, subject_id, chapter_id, completion_pct, explored_moments_json, completed_objectives_json, last_stage, updated_at) VALUES ('prog_demo_hist4', 'usr_demo_student', 'history', 'history_chapter_04', 65.0, '[\"childhood_shivneri\"]', '[\"early_training\"]', 'completed_intro', ?)",
        (now,),
    )
    conn.execute(
        "INSERT OR IGNORE INTO flashcard_items (card_id, student_id, subject_id, chapter_id, term, definition, ease_factor, interval_days, next_review_at, created_at) VALUES ('fc_demo_1', 'usr_demo_student', 'mathematics', 'mathematics_chapter_02', '[Demo] Pythagoras Theorem', 'In a right-angled triangle, square of hypotenuse equals sum of squares of the other two sides (a^2 + b^2 = c^2).', 2.5, 1, ?, ?)",
        (now, now),
    )
    conn.execute(
        "INSERT OR IGNORE INTO announcements (announcement_id, classroom_id, faculty_id, title, body, created_at) VALUES ('ann_demo_1', 'cls_demo_std10', 'usr_demo_faculty', '[Demo] Welcome to VidyaVerse Term 1', 'Complete the Pythagoras Practice Test and revise Swaraj flashcards this week.', ?)",
        (now,),
    )
    conn.execute(
        "INSERT OR IGNORE INTO teacher_feedback (feedback_id, classroom_id, faculty_id, student_id, subject_id, message, recommended_action_json, acknowledged, created_at) VALUES ('fb_demo_1', 'cls_demo_std10', 'usr_demo_faculty', 'usr_demo_student', 'history', '[Demo] Good grasp of early Swaraj events! Remember to distinguish Sambhaji Shahaji Bhosale from Chhatrapati Sambhaji Maharaj.', '{}', 0, ?)",
        (now,),
    )


def downgrade(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM teacher_feedback WHERE feedback_id = 'fb_demo_1' OR classroom_id = 'cls_demo_std10'")
    conn.execute("DELETE FROM announcements WHERE announcement_id = 'ann_demo_1' OR classroom_id = 'cls_demo_std10'")
    conn.execute("DELETE FROM flashcard_items WHERE card_id = 'fc_demo_1' OR student_id = 'usr_demo_student'")
    conn.execute("DELETE FROM lesson_progress WHERE progress_id = 'prog_demo_hist4' OR student_id = 'usr_demo_student'")
    conn.execute("DELETE FROM assessment_attempts WHERE attempt_id = 'aat_demo_hist_1' OR student_id = 'usr_demo_student'")
    conn.execute("DELETE FROM assessment_versions WHERE version_id = 'ver_demo_hist_1' OR assessment_id IN ('ass_demo_math_ch2', 'ass_demo_hist_ch6')")
    conn.execute("DELETE FROM assessments WHERE assessment_id IN ('ass_demo_math_ch2', 'ass_demo_hist_ch6')")
    conn.execute("DELETE FROM question_bank_items WHERE question_id LIKE 'qb_demo_%'")
    conn.execute("DELETE FROM classroom_enrollments WHERE classroom_id = 'cls_demo_std10' OR student_id = 'usr_demo_student'")
    conn.execute("DELETE FROM faculty_assignments WHERE classroom_id = 'cls_demo_std10' OR faculty_id = 'usr_demo_faculty'")
    conn.execute("DELETE FROM classrooms WHERE classroom_id = 'cls_demo_std10'")
    conn.execute("DELETE FROM auth_sessions WHERE user_id IN ('usr_demo_student', 'usr_demo_faculty')")
    conn.execute("DELETE FROM users WHERE user_id IN ('usr_demo_student', 'usr_demo_faculty')")
