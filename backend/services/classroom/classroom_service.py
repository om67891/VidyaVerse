"""
Classroom Management, Roster/Enrollment, Syllabus Planning, Feedback, Announcements, and Analytics + CSV Export.
Enforces strict classroom RBAC via assert_classroom_access.
"""
from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.core.security import record_audit_log
from backend.database.connection import get_db_connection
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import assert_classroom_access


def create_classroom(
    actor: UserProfile,
    name: str,
    standard: int,
    board_id: str = "maharashtra_ssc",
    section: str = "A",
) -> dict[str, Any]:
    cid = f"cls_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO classrooms (classroom_id, school_id, name, board_id, standard, section, academic_year, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, '2026-27', 1, ?)
            """,
            (cid, actor.school_id, name.strip(), board_id, int(standard), section.strip()[:8], now),
        )
        # Automatically assign creator faculty so they own their newly created batch
        conn.execute(
            "INSERT OR IGNORE INTO faculty_assignments (assignment_id, classroom_id, faculty_id, assigned_at) VALUES (?, ?, ?, ?)",
            (f"asg_{uuid.uuid4().hex[:8]}", cid, actor.user_id, now),
        )
        conn.commit()
    record_audit_log(actor.user_id, "create_classroom", "classroom", cid, "success")
    return {"classroom_id": cid, "name": name.strip(), "board_id": board_id, "standard": standard, "section": section}


def enroll_student_in_classroom(
    actor: UserProfile,
    classroom_id: str,
    student_username_or_id: str,
    roll_number: str = "",
) -> dict[str, Any]:
    assert_classroom_access(actor, classroom_id)
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        stu = conn.execute(
            "SELECT user_id, username, display_name FROM users WHERE (user_id = ? OR lower(username) = lower(?)) AND role = 'student' AND school_id = ?",
            (student_username_or_id.strip(), student_username_or_id.strip(), actor.school_id),
        ).fetchone()
        if not stu:
            raise ValueError("Student account not found in your school.")
        eid = f"enr_{uuid.uuid4().hex[:8]}"
        conn.execute(
            "INSERT OR IGNORE INTO classroom_enrollments (enrollment_id, classroom_id, student_id, roll_number, enrolled_at) VALUES (?, ?, ?, ?, ?)",
            (eid, classroom_id, stu["user_id"], roll_number.strip(), now),
        )
        conn.commit()
    return {"classroom_id": classroom_id, "student_id": stu["user_id"], "username": stu["username"], "display_name": stu["display_name"]}


def get_classroom_roster(actor: UserProfile, classroom_id: str) -> list[dict[str, Any]]:
    assert_classroom_access(actor, classroom_id)
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT u.user_id, u.username, u.display_name, u.standard, u.preferred_language, ce.roll_number, ce.enrolled_at
            FROM classroom_enrollments ce
            JOIN users u ON u.user_id = ce.student_id
            WHERE ce.classroom_id = ?
            ORDER BY ce.roll_number ASC, u.display_name ASC
            """,
            (classroom_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_syllabus_schedule(
    actor: UserProfile,
    classroom_id: str,
    subject_id: str,
    chapter_id: str,
    status: str = "planned",
    target_date: Optional[str] = None,
    notes: str = "",
) -> dict[str, Any]:
    assert_classroom_access(actor, classroom_id)
    now = datetime.now(timezone.utc).isoformat()
    sid = f"sch_{uuid.uuid4().hex[:8]}"
    with get_db_connection() as conn:
        existing = conn.execute(
            "SELECT schedule_id FROM syllabus_schedules WHERE classroom_id = ? AND subject_id = ? AND chapter_id = ?",
            (classroom_id, subject_id, chapter_id),
        ).fetchone()
        use_id = existing["schedule_id"] if existing else sid
        conn.execute(
            """
            INSERT OR REPLACE INTO syllabus_schedules
            (schedule_id, classroom_id, subject_id, chapter_id, faculty_id, target_date, status, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (use_id, classroom_id, subject_id, chapter_id, actor.user_id, target_date, status, notes.strip(), now),
        )
        conn.commit()
    return {"schedule_id": use_id, "classroom_id": classroom_id, "subject_id": subject_id, "chapter_id": chapter_id, "status": status, "target_date": target_date, "notes": notes}


def list_syllabus_schedules(actor: UserProfile, classroom_id: str) -> list[dict[str, Any]]:
    assert_classroom_access(actor, classroom_id)
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM syllabus_schedules WHERE classroom_id = ? ORDER BY subject_id, chapter_id",
            (classroom_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def send_teacher_feedback(
    actor: UserProfile,
    classroom_id: str,
    student_id: str,
    message: str,
    subject_id: Optional[str] = None,
    recommended_action: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    assert_classroom_access(actor, classroom_id)
    fid = f"fb_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        enrolled = conn.execute(
            "SELECT 1 FROM classroom_enrollments WHERE classroom_id = ? AND student_id = ?",
            (classroom_id, student_id),
        ).fetchone()
        if not enrolled:
            raise ValueError("Target student is not enrolled in this classroom.")
        conn.execute(
            """
            INSERT INTO teacher_feedback (feedback_id, classroom_id, faculty_id, student_id, subject_id, message, recommended_action_json, acknowledged, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (fid, classroom_id, actor.user_id, student_id, subject_id, message.strip(), json.dumps(recommended_action or {}), now),
        )
        conn.commit()
    return {"feedback_id": fid, "student_id": student_id, "message": message.strip(), "created_at": now}


def post_announcement(actor: UserProfile, classroom_id: str, title: str, body: str) -> dict[str, Any]:
    assert_classroom_access(actor, classroom_id)
    aid = f"ann_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO announcements (announcement_id, classroom_id, faculty_id, title, body, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (aid, classroom_id, actor.user_id, title.strip(), body.strip(), now),
        )
        conn.commit()
    return {"announcement_id": aid, "classroom_id": classroom_id, "title": title.strip(), "body": body.strip(), "created_at": now}


def get_classroom_analytics(actor: UserProfile, classroom_id: str) -> dict[str, Any]:
    """Compute denominator-transparent classroom and per-student mastery + assessment analytics directly from SQLite."""
    assert_classroom_access(actor, classroom_id)
    with get_db_connection() as conn:
        roster = conn.execute(
            """
            SELECT u.user_id, u.username, u.display_name, ce.roll_number
            FROM classroom_enrollments ce
            JOIN users u ON u.user_id = ce.student_id
            WHERE ce.classroom_id = ?
            ORDER BY ce.roll_number ASC, u.display_name ASC
            """,
            (classroom_id,),
        ).fetchall()

        assessments_cnt = conn.execute(
            "SELECT COUNT(*) FROM assessments WHERE classroom_id = ? AND status IN ('published','closed')",
            (classroom_id,),
        ).fetchone()[0]

        student_stats: list[dict[str, Any]] = []
        class_att_total = 0
        class_score_sum = 0.0
        class_max_sum = 0.0

        for s in roster:
            sid = s["user_id"]
            att_rows = conn.execute(
                """
                SELECT att.final_score, att.max_score, att.status
                FROM assessment_attempts att
                JOIN assessments ass ON ass.assessment_id = att.assessment_id
                WHERE ass.classroom_id = ? AND att.student_id = ? AND att.status IN ('submitted','graded','released')
                """,
                (classroom_id, sid),
            ).fetchall()
            completed_cnt = len(att_rows)
            s_score = sum(float(r["final_score"] or 0.0) for r in att_rows)
            s_max = sum(float(r["max_score"] or 0.0) for r in att_rows)
            class_att_total += completed_cnt
            class_score_sum += s_score
            class_max_sum += s_max

            prac = conn.execute(
                "SELECT COUNT(*) AS n, COALESCE(SUM(is_correct), 0) AS ok FROM practice_attempts WHERE student_id = ?",
                (sid,),
            ).fetchone()
            weak_topics = [
                r["topic_id"]
                for r in conn.execute(
                    "SELECT topic_id FROM objective_mastery WHERE student_id = ? AND mastery_score < 0.6 ORDER BY mastery_score ASC LIMIT 3",
                    (sid,),
                ).fetchall()
                if r["topic_id"]
            ]
            student_stats.append(
                {
                    "student_id": sid,
                    "username": s["username"],
                    "display_name": s["display_name"],
                    "roll_number": s["roll_number"],
                    "assessments_submitted": completed_cnt,
                    "assessments_assigned": assessments_cnt,
                    "assessment_marks_earned": round(s_score, 2),
                    "assessment_marks_possible": round(s_max, 2),
                    "assessment_pct": round((s_score / s_max) * 100.0, 1) if s_max > 0 else None,
                    "practice_attempts": int(prac["n"]),
                    "practice_correct": int(prac["ok"]),
                    "weak_topics": weak_topics,
                }
            )

    return {
        "classroom_id": classroom_id,
        "enrolled_count": len(roster),
        "published_assessments_count": assessments_cnt,
        "total_submissions": class_att_total,
        "class_average_pct": round((class_score_sum / class_max_sum) * 100.0, 1) if class_max_sum > 0 else None,
        "students": student_stats,
    }


def export_classroom_analytics_csv(actor: UserProfile, classroom_id: str) -> str:
    data = get_classroom_analytics(actor, classroom_id)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "student_id",
            "username",
            "display_name",
            "roll_number",
            "assessments_submitted",
            "assessments_assigned",
            "assessment_marks_earned",
            "assessment_marks_possible",
            "assessment_pct",
            "practice_attempts",
            "practice_correct",
            "weak_topics",
        ]
    )
    for st in data["students"]:
        writer.writerow(
            [
                st["student_id"],
                st["username"],
                st["display_name"],
                st["roll_number"],
                st["assessments_submitted"],
                st["assessments_assigned"],
                st["assessment_marks_earned"],
                st["assessment_marks_possible"],
                st["assessment_pct"] if st["assessment_pct"] is not None else "",
                st["practice_attempts"],
                st["practice_correct"],
                "; ".join(st["weak_topics"]),
            ]
        )
    return buf.getvalue()
