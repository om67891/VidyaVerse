"""
Faculty Student-by-Chapter Progress & Question Analytics Service (Section 8).

Enforces strict classroom RBAC, includes unstarted students, shows active slide times,
video watch time (HH:MM:SS or Tracking unavailable), quiz score/10 & attempts,
and counts each accepted student chatbot question exactly once (excluding retries,
assistant replies, and blocked requests).
"""
from __future__ import annotations

import json
from typing import Any, Optional

from backend.database.connection import get_db_connection
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import assert_classroom_access
from backend.services.standard4.catalog_std4 import get_std4_subjects, normalize_std4_subject_key
from backend.services.standard4.youtube_service import format_hms


def get_faculty_std4_progress_report(
    actor: UserProfile,
    classroom_id: Optional[str] = None,
    student_id: Optional[str] = None,
    subject_id: Optional[str] = None,
    chapter_id: Optional[str] = None,
    completion_status: Optional[str] = None,
) -> dict[str, Any]:
    norm_sub = normalize_std4_subject_key(subject_id) if subject_id else None

    with get_db_connection() as conn:
        if classroom_id:
            assert_classroom_access(actor, classroom_id)
            cls_rows = conn.execute(
                "SELECT classroom_id, name, standard, section FROM classrooms WHERE classroom_id = ?",
                (classroom_id,),
            ).fetchall()
        elif actor.is_admin:
            cls_rows = conn.execute(
                "SELECT classroom_id, name, standard, section FROM classrooms WHERE school_id = ? ORDER BY standard ASC, name ASC",
                (actor.school_id,),
            ).fetchall()
        else:
            cls_rows = conn.execute(
                """
                SELECT c.classroom_id, c.name, c.standard, c.section
                FROM classrooms c
                JOIN faculty_assignments fa ON fa.classroom_id = c.classroom_id
                WHERE fa.faculty_id = ?
                ORDER BY c.standard ASC, c.name ASC
                """,
                (actor.user_id,),
            ).fetchall()

        allowed_cls_ids = [r["classroom_id"] for r in cls_rows]
        cls_name_map = {r["classroom_id"]: r["name"] for r in cls_rows}
        if not allowed_cls_ids:
            return {"rows": [], "subject_question_totals": [], "filters": {"students": [], "subjects": []}}

        placeholders = ",".join("?" for _ in allowed_cls_ids)
        stu_sql = f"""
            SELECT DISTINCT u.user_id, u.username, u.display_name, ce.classroom_id, ce.roll_number
            FROM classroom_enrollments ce
            JOIN users u ON u.user_id = ce.student_id
            WHERE ce.classroom_id IN ({placeholders}) AND u.role = 'student'
        """
        stu_params: list[Any] = list(allowed_cls_ids)
        if student_id:
            stu_sql += " AND u.user_id = ?"
            stu_params.append(student_id)
        stu_sql += " ORDER BY ce.roll_number ASC, u.display_name ASC"
        enrolled_students = conn.execute(stu_sql, tuple(stu_params)).fetchall()

        # Deduplicate students if enrolled in multiple assigned classrooms while keeping primary classroom label
        students_seen: dict[str, dict[str, Any]] = {}
        for st in enrolled_students:
            if st["user_id"] not in students_seen:
                students_seen[st["user_id"]] = {
                    "student_id": st["user_id"],
                    "username": st["username"],
                    "display_name": st["display_name"],
                    "classroom_id": st["classroom_id"],
                    "classroom_name": cls_name_map.get(st["classroom_id"], st["classroom_id"]),
                }
        students_list = list(students_seen.values())
        if not students_list:
            return {"rows": [], "subject_question_totals": [], "filters": {"students": [], "subjects": []}}

        subjects = get_std4_subjects()
        if norm_sub:
            subjects = [s for s in subjects if s.subject_id == norm_sub]

        # Preload chapter video configs
        vid_map = {
            r["chapter_id"]: dict(r)
            for r in conn.execute("SELECT * FROM chapter_videos").fetchall()
        }

        stu_ids = list(students_seen.keys())
        stu_ph = ",".join("?" for _ in stu_ids)

        # Preload chapter learning states
        state_map: dict[tuple[str, str], dict[str, Any]] = {}
        for r in conn.execute(
            f"SELECT * FROM chapter_learning_state WHERE student_id IN ({stu_ph})",
            tuple(stu_ids),
        ).fetchall():
            state_map[(r["student_id"], r["chapter_id"])] = dict(r)

        # Preload slide progress
        slide_prog_map: dict[tuple[str, str, int], list[dict[str, Any]]] = {}
        for r in conn.execute(
            f"SELECT student_id, chapter_id, deck_version, slide_number, active_seconds FROM chapter_slide_progress WHERE student_id IN ({stu_ph})",
            tuple(stu_ids),
        ).fetchall():
            slide_prog_map.setdefault((r["student_id"], r["chapter_id"], int(r["deck_version"])), []).append(dict(r))

        # Preload video watch totals
        watch_map: dict[tuple[str, str], int] = {}
        for r in conn.execute(
            f"SELECT student_id, chapter_id, COALESCE(SUM(watched_seconds), 0) AS sec FROM chapter_video_watch WHERE student_id IN ({stu_ph}) GROUP BY student_id, chapter_id",
            tuple(stu_ids),
        ).fetchall():
            watch_map[(r["student_id"], r["chapter_id"])] = int(r["sec"])

        # Preload active / latest quiz attempts
        quiz_att_map: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for r in conn.execute(
            f"SELECT student_id, chapter_id, status, score, started_at, submitted_at FROM chapter_quiz_attempts WHERE student_id IN ({stu_ph}) ORDER BY started_at DESC",
            tuple(stu_ids),
        ).fetchall():
            quiz_att_map.setdefault((r["student_id"], r["chapter_id"]), []).append(dict(r))

        # Preload accepted student chatbot questions (count each accepted user message ONCE, never retries/assistant/blocked)
        chap_q_counts: dict[tuple[str, str], int] = {}
        subj_q_totals: dict[tuple[str, str], dict[str, int]] = {}
        msg_rows = conn.execute(
            f"""
            SELECT m.message_id, c.user_id AS student_id, c.subject_id AS conv_sub,
                   m.subject_id AS msg_sub, c.chapter_id AS conv_chap, m.originating_chapter_id AS orig_chap
            FROM messages m
            JOIN conversations c ON c.conversation_id = m.conversation_id
            WHERE c.user_id IN ({stu_ph})
              AND m.role = 'user'
              AND COALESCE(m.status, 'completed') = 'completed'
              AND COALESCE(c.is_deleted, 0) = 0
            """,
            tuple(stu_ids),
        ).fetchall()
        for mr in msg_rows:
            sid = mr["student_id"]
            s_id = normalize_std4_subject_key(mr["msg_sub"] or mr["conv_sub"] or "")
            eff_chap = (mr["orig_chap"] or mr["conv_chap"] or "").strip() or None
            bucket = subj_q_totals.setdefault((sid, s_id), {"chapter_attributed": 0, "unassigned_whole_book": 0, "total_questions": 0})
            bucket["total_questions"] += 1
            if eff_chap:
                bucket["chapter_attributed"] += 1
                chap_q_counts[(sid, eff_chap)] = chap_q_counts.get((sid, eff_chap), 0) + 1
            else:
                bucket["unassigned_whole_book"] += 1

        from backend.services.standard4.reader import chapters, revision
        seen_map = {}
        for visit in conn.execute(f"SELECT DISTINCT student,chapter,version,scene FROM reader_events WHERE student IN ({stu_ph})",tuple(stu_ids)):
            book=chapters().get(visit["chapter"])
            if book and revision(book)==visit["version"]:
                seen_map.setdefault((visit["student"],visit["chapter"]),set()).add(visit["scene"])

    rows: list[dict[str, Any]] = []
    for stu in students_list:
        sid = stu["student_id"]
        for subj in subjects:
            for ch in subj.chapters:
                if chapter_id and ch.chapter_id != chapter_id:
                    continue
                st = state_map.get((sid, ch.chapter_id))
                ver = int(st["pinned_deck_version"]) if st else 1
                sp_list = slide_prog_map.get((sid, ch.chapter_id, ver), [])
                distinct_slides = len({int(x["slide_number"]) for x in sp_list if 1 <= int(x["slide_number"]) <= 10})
                total_scenes = 10
                if ch.chapter_id in chapters():
                    total_scenes=len(chapters()[ch.chapter_id]["scenes"])
                    distinct_slides=len(seen_map.get((sid,ch.chapter_id),set()))
                active_per_slide = {str(x["slide_number"]): int(x["active_seconds"]) for x in sp_list}
                total_slide_sec = sum(active_per_slide.values())

                att_list = quiz_att_map.get((sid, ch.chapter_id), [])
                has_active_quiz = any(a["status"] == "in_progress" for a in att_list)
                latest_sub = next((a for a in att_list if a["status"] == "submitted"), None)

                completed = bool(st and st["completed"])
                if completed:
                    c_status = "completed"
                elif st and st["quiz_unlocked"]:
                    c_status = "quiz_ready"
                elif distinct_slides > 0 or has_active_quiz:
                    c_status = "in_progress"
                else:
                    c_status = "not_started"

                if completion_status and completion_status != "all" and c_status != completion_status:
                    continue

                v_info = vid_map.get(ch.chapter_id)
                track_ok = bool(
                    v_info
                    and v_info.get("review_status") == "approved"
                    and v_info.get("made_for_kids") == "false"
                    and v_info.get("tracking_allowed")
                )
                watch_sec = watch_map.get((sid, ch.chapter_id), 0) if track_ok else None

                quiz_state = "in_progress" if has_active_quiz else ("submitted" if latest_sub else "not_started")
                last_act = st["last_activity_at"] if st else (att_list[0]["started_at"] if att_list else None)

                rows.append(
                    {
                        "student_id": sid,
                        "student_name": stu["display_name"],
                        "student_username": stu["username"],
                        "classroom_id": stu["classroom_id"],
                        "classroom_name": stu["classroom_name"],
                        "subject_id": subj.subject_id,
                        "subject_name": subj.name,
                        "chapter_id": ch.chapter_id,
                        "chapter_number": ch.chapter_number,
                        "chapter_title": ch.title,
                        "completion_pct": float(st["completion_pct"]) if st else 0.0,
                        "completion_status": c_status,
                        "distinct_slides_viewed": distinct_slides, "scene_count":total_scenes,
                        "last_slide_number": int(st["last_slide_number"]) if st else 0,
                        "active_seconds_per_slide": active_per_slide,
                        "total_slide_seconds": total_slide_sec,
                        "total_slide_hms": format_hms(total_slide_sec),
                        "video_tracking_status": "tracked" if (track_ok and (watch_sec or 0) > 0) else ("zero" if track_ok else "unavailable"),
                        "video_watch_seconds": watch_sec,
                        "video_watch_hms": format_hms(watch_sec) if track_ok else "Tracking unavailable",
                        "quiz_state": quiz_state,
                        "score_out_of_10": int(round(float(st["last_score"]))) if (st and st["last_score"] is not None) else None,
                        "best_score_out_of_10": int(round(float(st["best_score"]))) if (st and st["best_score"] is not None) else None,
                        "attempt_count": int(st["attempt_count"]) if st else 0,
                        "last_activity_at": last_act,
                        "completed_at": st["completed_at"] if st else None,
                        "questions_asked_from_chapter": chap_q_counts.get((sid, ch.chapter_id), 0),
                    }
                )

    totals_list: list[dict[str, Any]] = []
    for stu in students_list:
        for subj in subjects:
            t = subj_q_totals.get((stu["student_id"], subj.subject_id), {"chapter_attributed": 0, "unassigned_whole_book": 0, "total_questions": 0})
            totals_list.append(
                {
                    "student_id": stu["student_id"],
                    "student_name": stu["display_name"],
                    "subject_id": subj.subject_id,
                    "subject_name": subj.name,
                    "chapter_attributed_questions": t["chapter_attributed"],
                    "unassigned_whole_book_questions": t["unassigned_whole_book"],
                    "total_questions": t["total_questions"],
                }
            )

    return {
        "rows": rows,
        "subject_question_totals": totals_list,
        "filters": {
            "classrooms": [dict(r) for r in cls_rows],
            "students": students_list,
            "subjects": [{"subject_id": s.subject_id, "name": s.name, "chapters_count": len(s.chapters)} for s in get_std4_subjects()],
        },
    }
