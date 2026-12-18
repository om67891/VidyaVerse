"""
Versioned Assessment & Board-Pattern Test Engine:
- Question Bank CRUD grounded to board/standard/subject/chapter + optional citation chunk
- Chapter & Board-Pattern Blueprint Paper Builder (with optional Grok-assisted generation or curriculum fallback)
- Versioned Publish (freezes snapshot so in-flight students never shift mid-exam)
- Student Timed Attempt Runner (server clock, answer-key stripping, idempotent autosave, single submit)
- Auto-grading for MCQ/Numeric + Faculty Rubric-Assisted Descriptive Marking + Audit-Logged Grade Overrides & Result Release
"""
from __future__ import annotations

import json
import uuid
from fastapi import HTTPException
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from backend.core.security import record_audit_log
from backend.database.connection import get_db_connection
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import assert_classroom_access
from backend.services.catalog import canonical_subject_id_for_api


def create_question_bank_item(
    actor: UserProfile,
    board_id: str,
    standard: int,
    subject_id: str,
    chapter_id: Optional[str],
    question_type: str,
    difficulty: str,
    marks: int,
    prompt_text: str,
    options: list[str],
    answer_key: dict[str, Any],
    rubric: Optional[dict[str, Any]] = None,
    citation_chunk_id: Optional[str] = None,
    replaces: Optional[str] = None,
) -> dict[str, Any]:
    api_sub = canonical_subject_id_for_api(subject_id)
    qid = f"qb_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        if replaces:
            updated = conn.execute(
                """UPDATE question_bank_items SET status='archived'
                   WHERE question_id=? AND school_id=? AND created_by=? AND subject_id=? AND status='approved'""",
                (replaces, actor.school_id, actor.user_id, api_sub))
            if updated.rowcount != 1:
                raise HTTPException(409, "Only your current question can be revised.")
        conn.execute(
            """
            INSERT INTO question_bank_items
            (question_id, school_id, created_by, board_id, standard, subject_id, chapter_id, question_type, difficulty, marks, prompt_text, options_json, answer_key_json, rubric_json, citation_chunk_id, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?)
            """,
            (
                qid,
                actor.school_id,
                actor.user_id,
                board_id,
                int(standard),
                api_sub,
                chapter_id,
                question_type,
                difficulty,
                int(marks),
                prompt_text.strip(),
                json.dumps(options, ensure_ascii=False),
                json.dumps(answer_key, ensure_ascii=False),
                json.dumps(rubric or {}, ensure_ascii=False),
                citation_chunk_id,
                now,
            ),
        )
        conn.commit()
    return {
        "question_id": qid,
        "subject_id": api_sub,
        "chapter_id": chapter_id,
        "question_type": question_type,
        "marks": int(marks),
        "prompt_text": prompt_text.strip(),
        "options": options,
        "answer_key": answer_key,
    }


def list_question_bank_items(
    actor: UserProfile,
    subject_id: Optional[str] = None,
    chapter_id: Optional[str] = None,
    standard: Optional[int] = None,
) -> list[dict[str, Any]]:
    with get_db_connection() as conn:
        sql = "SELECT * FROM question_bank_items WHERE school_id = ? AND status != 'archived'"
        params: list[Any] = [actor.school_id]
        if subject_id:
            sql += " AND subject_id = ?"
            params.append(canonical_subject_id_for_api(subject_id))
        if chapter_id:
            sql += " AND chapter_id = ?"
            params.append(chapter_id)
        if standard is not None:
            sql += " AND standard = ?"
            params.append(int(standard))
        sql += " ORDER BY created_at DESC LIMIT 200"
        rows = conn.execute(sql, tuple(params)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["options"] = json.loads(d.pop("options_json", "[]"))
        d["answer_key"] = json.loads(d.pop("answer_key_json", "{}"))
        d["rubric"] = json.loads(d.pop("rubric_json", "{}"))
        out.append(d)
    return out


def create_assessment(
    actor: UserProfile,
    classroom_id: str,
    title: str,
    kind: str,
    subject_id: str,
    chapter_id: Optional[str],
    board_id: str,
    standard: int,
    duration_minutes: int,
    question_ids: list[str],
    due_at: Optional[str] = None,
) -> dict[str, Any]:
    assert_classroom_access(actor, classroom_id)
    api_sub = canonical_subject_id_for_api(subject_id)
    aid = f"ass_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    if not question_ids:
        raise ValueError("Select at least one question to build an assessment.")

    with get_db_connection() as conn:
        placeholders = ",".join("?" for _ in question_ids)
        q_rows = conn.execute(
            f"SELECT question_id, marks FROM question_bank_items WHERE question_id IN ({placeholders}) AND school_id = ? AND subject_id = ? AND status = 'approved' AND (? IS NULL OR chapter_id=?)",
            (*question_ids, actor.school_id, api_sub, chapter_id, chapter_id),
        ).fetchall()
        marks_map = {r["question_id"]: int(r["marks"]) for r in q_rows}
        valid_qids = [qid for qid in question_ids if qid in marks_map]
        if len(set(valid_qids)) != len(question_ids):
            raise ValueError("None of the selected question IDs exist in your school question bank.")
        total_marks = sum(marks_map[q] for q in valid_qids)

        conn.execute(
            """
            INSERT INTO assessments
            (assessment_id, classroom_id, faculty_id, title, kind, subject_id, chapter_id, board_id, standard, duration_minutes, total_marks, status, due_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)
            """,
            (aid, classroom_id, actor.user_id, title.strip(), kind, api_sub, chapter_id, board_id, int(standard), int(duration_minutes), total_marks, due_at, now),
        )
        for idx, qid in enumerate(valid_qids, 1):
            conn.execute(
                "INSERT INTO assessment_questions (assessment_id, question_id, position) VALUES (?, ?, ?)",
                (aid, qid, idx),
            )
        conn.commit()
    return {"assessment_id": aid, "title": title.strip(), "status": "draft", "total_marks": total_marks, "question_count": len(valid_qids)}


def publish_assessment(actor: UserProfile, assessment_id: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        ass = conn.execute("SELECT * FROM assessments WHERE assessment_id = ?", (assessment_id,)).fetchone()
        if not ass:
            raise ValueError("Assessment not found.")
        assert_classroom_access(actor, ass["classroom_id"])
        if ass["status"] != "draft":
            raise ValueError("Published versions are locked.")

        q_rows = conn.execute(
            """
            SELECT qb.*, COALESCE(aq.marks_override, qb.marks) AS effective_marks, aq.position
            FROM assessment_questions aq
            JOIN question_bank_items qb ON qb.question_id = aq.question_id
            WHERE aq.assessment_id = ?
            ORDER BY aq.position ASC
            """,
            (assessment_id,),
        ).fetchall()
        if not q_rows:
            raise ValueError("Assessment has no questions.")

        ver_num = conn.execute("SELECT COALESCE(MAX(version_number), 0) FROM assessment_versions WHERE assessment_id = ?", (assessment_id,)).fetchone()[0] + 1
        vid = f"ver_{uuid.uuid4().hex[:10]}"
        snapshot = []
        total_m = 0
        for r in q_rows:
            em = int(r["effective_marks"])
            total_m += em
            snapshot.append(
                {
                    "question_id": r["question_id"],
                    "position": r["position"],
                    "question_type": r["question_type"],
                    "difficulty": r["difficulty"],
                    "marks": em,
                    "prompt_text": r["prompt_text"],
                    "options": json.loads(r["options_json"] or "[]"),
                    "answer_key": json.loads(r["answer_key_json"] or "{}"),
                    "rubric": json.loads(r["rubric_json"] or "{}"),
                    "citation_chunk_id": r["citation_chunk_id"],
                }
            )

        conn.execute(
            "INSERT INTO assessment_versions (version_id, assessment_id, version_number, questions_snapshot_json, published_at) VALUES (?, ?, ?, ?, ?)",
            (vid, assessment_id, ver_num, json.dumps(snapshot, ensure_ascii=False), now),
        )
        conn.execute(
            "UPDATE assessments SET status = 'published', published_version_id = ?, total_marks = ? WHERE assessment_id = ?",
            (vid, total_m, assessment_id),
        )
        conn.commit()
    record_audit_log(actor.user_id, "publish_assessment", "assessment", assessment_id, "published", {"version_id": vid})
    return {"assessment_id": assessment_id, "version_id": vid, "version_number": ver_num, "status": "published", "total_marks": total_m}


def _strip_answer_keys(questions_snapshot: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Strictly remove private answer_key and rubric grading secrets from student-facing payloads."""
    safe: list[dict[str, Any]] = []
    for q in questions_snapshot:
        safe.append(
            {
                "question_id": q["question_id"],
                "position": q["position"],
                "question_type": q["question_type"],
                "difficulty": q["difficulty"],
                "marks": q["marks"],
                "prompt_text": q["prompt_text"],
                "options": q.get("options", []),
            }
        )
    return safe


def start_or_resume_attempt(student: UserProfile, assessment_id: str) -> dict[str, Any]:
    if student.role != "student":
        raise PermissionError("Only enrolled students can start an assessment attempt.")
    now_dt = datetime.now(timezone.utc)
    with get_db_connection() as conn:
        ass = conn.execute("SELECT * FROM assessments WHERE assessment_id = ? AND status = 'published'", (assessment_id,)).fetchone()
        if not ass or not ass["published_version_id"]:
            raise ValueError("Published assessment not found.")
        assert_classroom_access(student, ass["classroom_id"])

        ver = conn.execute("SELECT * FROM assessment_versions WHERE version_id = ?", (ass["published_version_id"],)).fetchone()
        snapshot = json.loads(ver["questions_snapshot_json"])

        existing = conn.execute(
            "SELECT * FROM assessment_attempts WHERE assessment_id = ? AND version_id = ? AND student_id = ?",
            (assessment_id, ver["version_id"], student.user_id),
        ).fetchone()
        if existing:
            saved_ans = {
                r["question_id"]: json.loads(r["answer_json"])
                for r in conn.execute("SELECT question_id, answer_json FROM assessment_answers WHERE attempt_id = ?", (existing["attempt_id"],)).fetchall()
            }
            if existing["status"] == "released":
                # Student sees released grades & feedback
                graded_rows = [
                    dict(r)
                    for r in conn.execute("SELECT * FROM assessment_answers WHERE attempt_id = ?", (existing["attempt_id"],)).fetchall()
                ]
                return {
                    "attempt_id": existing["attempt_id"],
                    "assessment_id": assessment_id,
                    "title": ass["title"],
                    "status": "released",
                    "server_now": now_dt.isoformat(),
                    "server_deadline_at": existing["server_deadline_at"],
                    "final_score": existing["final_score"],
                    "max_score": existing["max_score"],
                    "questions": _strip_answer_keys(snapshot),
                    "answers": saved_ans,
                    "graded_answers": graded_rows,
                }
            return {
                "attempt_id": existing["attempt_id"],
                "assessment_id": assessment_id,
                "title": ass["title"],
                "status": existing["status"],
                "server_now": now_dt.isoformat(),
                "server_deadline_at": existing["server_deadline_at"],
                "max_score": existing["max_score"],
                "questions": _strip_answer_keys(snapshot),
                "answers": saved_ans,
            }

        att_id = f"aat_{uuid.uuid4().hex[:10]}"
        deadline_dt = now_dt + timedelta(minutes=int(ass["duration_minutes"]))
        conn.execute(
            """
            INSERT INTO assessment_attempts
            (attempt_id, assessment_id, version_id, student_id, started_at, server_deadline_at, status, max_score)
            VALUES (?, ?, ?, ?, ?, ?, 'in_progress', ?)
            """,
            (att_id, assessment_id, ver["version_id"], student.user_id, now_dt.isoformat(), deadline_dt.isoformat(), float(ass["total_marks"])),
        )
        conn.commit()
    return {
        "attempt_id": att_id,
        "assessment_id": assessment_id,
        "title": ass["title"],
        "status": "in_progress",
        "server_now": now_dt.isoformat(),
        "server_deadline_at": deadline_dt.isoformat(),
        "max_score": float(ass["total_marks"]),
        "questions": _strip_answer_keys(snapshot),
        "answers": {},
    }


def autosave_attempt_answer(student: UserProfile, attempt_id: str, question_id: str, answer_payload: dict[str, Any]) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        att = conn.execute("SELECT * FROM assessment_attempts WHERE attempt_id = ? AND student_id = ?", (attempt_id, student.user_id)).fetchone()
        if not att:
            raise ValueError("Attempt not found.")
        if att["server_deadline_at"] and datetime.now(timezone.utc) > datetime.fromisoformat(att["server_deadline_at"]):
            raise ValueError("Submission window closed.")
        if att["status"] != "in_progress":
            raise ValueError("Attempt is already submitted and locked.")
        conn.execute(
            """
            INSERT INTO assessment_answers (attempt_id, question_id, answer_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(attempt_id, question_id) DO UPDATE SET answer_json = excluded.answer_json, updated_at = excluded.updated_at
            """,
            (attempt_id, question_id, json.dumps(answer_payload, ensure_ascii=False), now_iso),
        )
        conn.commit()
    return {"status": "saved", "attempt_id": attempt_id, "question_id": question_id, "saved_at": now_iso}


def submit_attempt(student: UserProfile, attempt_id: str, final_answers: Optional[dict[str, dict[str, Any]]] = None) -> dict[str, Any]:
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()
    with get_db_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        att = conn.execute("SELECT * FROM assessment_attempts WHERE attempt_id = ? AND student_id = ?", (attempt_id, student.user_id)).fetchone()
        if not att:
            raise ValueError("Attempt not found.")
        if att["server_deadline_at"] and datetime.now(timezone.utc) > datetime.fromisoformat(att["server_deadline_at"]):
            raise ValueError("Submission window closed.")
        if att["status"] != "in_progress":
            raise ValueError("Duplicate submission rejected: attempt already submitted.")

        if final_answers:
            for qid, ans_p in final_answers.items():
                conn.execute(
                    """
                    INSERT INTO assessment_answers (attempt_id, question_id, answer_json, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(attempt_id, question_id) DO UPDATE SET answer_json = excluded.answer_json, updated_at = excluded.updated_at
                    """,
                    (attempt_id, qid, json.dumps(ans_p, ensure_ascii=False), now_iso),
                )

        ver = conn.execute("SELECT questions_snapshot_json FROM assessment_versions WHERE version_id = ?", (att["version_id"],)).fetchone()
        snapshot = json.loads(ver["questions_snapshot_json"])
        saved_map = {
            r["question_id"]: json.loads(r["answer_json"])
            for r in conn.execute("SELECT question_id, answer_json FROM assessment_answers WHERE attempt_id = ?", (attempt_id,)).fetchall()
        }

        auto_score = 0.0
        for q in snapshot:
            qid = q["question_id"]
            qtype = q["question_type"]
            max_m = float(q["marks"])
            key = q.get("answer_key") or {}
            ans = saved_map.get(qid) or {}
            is_cor: Optional[int] = None
            awarded = 0.0
            feedback = ""

            if qtype == "mcq":
                chosen = ans.get("selected_index")
                expected = key.get("correct_index")
                if type(chosen) is int and chosen == expected:
                    is_cor = 1
                    awarded = max_m
                    feedback = "Correct objective answer."
                else:
                    is_cor = 0
                    feedback = "Incorrect selection."
            elif qtype == "numeric":
                try:
                    stu_num = float(str(ans.get("value", "")).strip())
                    exp_num = float(key.get("expected_value"))
                    tol = float(key.get("tolerance", 0.01))
                    if abs(stu_num - exp_num) <= tol:
                        is_cor = 1
                        awarded = max_m
                        feedback = "Verified numeric match."
                    else:
                        is_cor = 0
                        feedback = f"Expected numeric value {exp_num}."
                except Exception:
                    is_cor = 0
                    feedback = "Invalid or missing numeric response."
            else:
                # Descriptive / short answer: keyword rubric assist pending faculty review
                stu_txt = str(ans.get("text", "")).lower()
                keywords = [str(k).lower() for k in (q.get("rubric") or {}).get("keywords", [])]
                if keywords:
                    hits = sum(1 for kw in keywords if kw in stu_txt)
                    awarded = round(max_m * (hits / len(keywords)), 2)
                    feedback = f"Rubric keyword match: {hits}/{len(keywords)} criteria matched (pending teacher review)."
                else:
                    feedback = "Pending faculty rubric grading."

            auto_score += awarded
            conn.execute(
                """
                INSERT INTO assessment_answers (attempt_id, question_id, answer_json, is_correct, awarded_marks, max_marks, rubric_feedback, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(attempt_id, question_id) DO UPDATE SET
                    is_correct = excluded.is_correct,
                    awarded_marks = excluded.awarded_marks,
                    max_marks = excluded.max_marks,
                    rubric_feedback = excluded.rubric_feedback,
                    updated_at = excluded.updated_at
                """,
                (attempt_id, qid, json.dumps(ans, ensure_ascii=False), is_cor, awarded, max_m, feedback, now_iso),
            )

        conn.execute(
            """
            UPDATE assessment_attempts
            SET status = 'submitted', submitted_at = ?, auto_score = ?, final_score = ?
            WHERE attempt_id = ?
            """,
            (now_iso, round(auto_score, 2), round(auto_score, 2), attempt_id),
        )
        conn.commit()
    return {"attempt_id": attempt_id, "status": "submitted", "max_score": att["max_score"]}


def override_grade_and_optional_release(
    faculty: UserProfile,
    attempt_id: str,
    overrides: list[dict[str, Any]],
    release: bool = False,
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        att = conn.execute(
            """
            SELECT att.*, ass.classroom_id
            FROM assessment_attempts att
            JOIN assessments ass ON ass.assessment_id = att.assessment_id
            WHERE att.attempt_id = ?
            """,
            (attempt_id,),
        ).fetchone()
        if not att:
            raise ValueError("Attempt not found.")
        assert_classroom_access(faculty, att["classroom_id"])

        if att["status"] not in ("submitted", "graded"):
            raise ValueError("Only pending submissions may be graded.")
        for ov in overrides:
            qid = ov["question_id"]
            new_marks = float(ov["new_marks"])
            reason = str(ov.get("reason") or "").strip()
            if not reason:
                raise ValueError("A reason is mandatory for grade override auditability.")
            ans_row = conn.execute(
                "SELECT awarded_marks, max_marks FROM assessment_answers WHERE attempt_id = ? AND question_id = ?",
                (attempt_id, qid),
            ).fetchone()
            if not ans_row:
                continue
            old_marks = float(ans_row["awarded_marks"] or 0.0)
            capped = max(0.0, min(float(ans_row["max_marks"]), new_marks))
            conn.execute(
                "UPDATE assessment_answers SET awarded_marks = ?, rubric_feedback = ? WHERE attempt_id = ? AND question_id = ?",
                (capped, ov.get("feedback") or f"Faculty graded: {reason}", attempt_id, qid),
            )
            conn.execute(
                """
                INSERT INTO grade_overrides (override_id, attempt_id, question_id, faculty_id, old_marks, new_marks, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (f"ov_{uuid.uuid4().hex[:10]}", attempt_id, qid, faculty.user_id, old_marks, capped, reason, now_iso),
            )

        total_final = conn.execute(
            "SELECT COALESCE(SUM(awarded_marks), 0.0) FROM assessment_answers WHERE attempt_id = ?",
            (attempt_id,),
        ).fetchone()[0]
        new_status = "released" if release else "graded"
        conn.execute(
            """
            UPDATE assessment_attempts
            SET final_score = ?, manual_score = ?, status = ?, released_by = ?, released_at = ?
            WHERE attempt_id = ?
            """,
            (round(float(total_final), 2), round(float(total_final), 2), new_status, faculty.user_id if release else None, now_iso if release else None, attempt_id),
        )
        conn.commit()
    record_audit_log(faculty.user_id, "grade_override_release", "assessment_attempt", attempt_id, new_status)
    return {"attempt_id": attempt_id, "status": new_status, "final_score": round(float(total_final), 2), "max_score": att["max_score"]}
