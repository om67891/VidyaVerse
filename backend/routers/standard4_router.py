"""Standard IV Syllabus API routes: 10-slide lessons, read-aloud state, YouTube watch tracking, slide-locked quizzes, global chat lock, whole-book History chat, and faculty progress."""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.database.connection import get_db_connection
from backend.repositories.conversation_repository import get_conversation_repository
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import require_faculty, require_student
from backend.services.standard4.analytics_service import get_faculty_std4_progress_report
from backend.services.standard4.catalog_std4 import (
    get_std4_chapter,
    get_std4_subject,
    get_std4_subjects,
    normalize_std4_subject_key,
    resolve_std4_chapter_id,
)
from backend.services.standard4.deck_service import get_student_deck_with_progress, record_slide_view
from backend.services.standard4.quiz_lock_service import (
    _build_graded_result,
    _strip_private_quiz_fields,
    get_active_quiz_lock,
    save_quiz_answer,
    start_or_resume_quiz_attempt,
    submit_quiz_attempt,
)
from backend.services.standard4.youtube_service import (
    faculty_save_chapter_video,
    get_chapter_video_for_student,
    is_youtube_api_configured,
    list_chapter_videos_for_faculty,
    record_video_watch_event,
    report_broken_chapter_video,
    search_youtube_candidates_for_chapter,
)

router = APIRouter(tags=["Standard IV Syllabus"])


class SlideViewRequest(BaseModel):
    subject_id: str
    slide_number: int = Field(..., ge=1, le=10)
    active_seconds_delta: int = Field(0, ge=0, le=60)
    deck_version: Optional[int] = None
    client_event_id: Optional[str] = Field(None, max_length=120)


class VideoTrackRequest(BaseModel):
    subject_id: str
    video_id: str = Field(..., min_length=3, max_length=40)
    delta_seconds: int = Field(..., ge=1, le=30)
    position_seconds: float = Field(0.0, ge=0.0)
    is_replay: bool = False
    client_event_id: Optional[str] = Field(None, max_length=120)


class BrokenVideoReportRequest(BaseModel):
    subject_id: str
    reason: str = Field("embed_error", max_length=120)


class QuizStartRequest(BaseModel):
    subject_id: str


class QuizAnswerRequest(BaseModel):
    question_index: int = Field(..., ge=0, le=9)
    selected_index: int = Field(..., ge=0, le=3)


class QuizSubmitRequest(BaseModel):
    answers: Optional[dict[str, int]] = None
    idempotency_key: Optional[str] = Field(None, max_length=120)


class WholeBookHistoryThreadRequest(BaseModel):
    launch_chapter_id: Optional[str] = None
    persona_id: str = "shivaji_maharaj"


class FacultySaveVideoRequest(BaseModel):
    subject_id: str
    youtube_video_id: str = Field(..., min_length=3, max_length=160)
    review_status: str = Field("approved", pattern="^(approved|blocked|broken|needs_review)$")
    made_for_kids: Optional[str] = Field(None, pattern="^(true|false|unknown)$")
    title: Optional[str] = None
    channel_title: Optional[str] = None
    educator_notes: str = ""
    fallback_video_id: str = ""
    verify_with_api: bool = True


@router.get("/api/std4/subjects")
def list_std4_subjects(user: UserProfile = Depends(require_student)) -> dict[str, Any]:
    """Return the exact 5 Standard IV subjects in canonical order with real readiness and student progress."""
    subjects = get_std4_subjects()
    with get_db_connection() as conn:
        state_rows = conn.execute(
            """
            SELECT chapter_id, completion_pct, quiz_unlocked, completed, last_score, attempt_count, last_slide_number
            FROM chapter_learning_state
            WHERE student_id = ?
            """,
            (user.user_id,),
        ).fetchall()
    state_map = {r["chapter_id"]: dict(r) for r in state_rows}

    out = []
    for s in subjects:
        s_dict = s.model_dump()
        ch_list = []
        completed_count = 0
        indexed_count = 0
        for ch in s.chapters:
            if ch.indexed:
                indexed_count += 1
            st = state_map.get(ch.chapter_id, {})
            if st.get("completed"):
                completed_count += 1
            cd = ch.model_dump()
            cd["student_progress"] = {
                "completion_pct": float(st.get("completion_pct", 0.0)),
                "quiz_unlocked": bool(st.get("quiz_unlocked", 0)),
                "completed": bool(st.get("completed", 0)),
                "last_score": int(round(st["last_score"])) if st.get("last_score") is not None else None,
                "attempt_count": int(st.get("attempt_count", 0)),
                "last_slide_number": int(st.get("last_slide_number", 1)),
            }
            ch_list.append(cd)
        s_dict["chapters"] = ch_list
        s_dict["total_chapters"] = len(ch_list)
        s_dict["indexed_chapters"] = indexed_count
        s_dict["completed_chapters"] = completed_count
        s_dict["readiness_status"] = "ready" if ch_list and indexed_count == len(ch_list) else ("partial" if indexed_count > 0 else "not_indexed")
        out.append(s_dict)

    return {"standard": 4, "board_id": "maharashtra_ssc", "medium": "English", "subjects": out}


@router.get("/api/std4/subjects/{subject_id}/chapters/{chapter_id}/experience")
def get_chapter_experience(
    subject_id: str,
    chapter_id: str,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    """Load the 10-slide interactive deck, server progress, verified video metadata, and quiz state."""
    subj = get_std4_subject(subject_id)
    if not subj:
        raise HTTPException(status_code=404, detail=f"Standard IV subject not found: {subject_id}")

    ch = get_std4_chapter(chapter_id, subj.subject_id)
    if not ch or ch.subject_id != subj.subject_id:
        raise HTTPException(
            status_code=404,
            detail=f"Chapter '{chapter_id}' does not belong to Standard IV subject '{subj.subject_id}'.",
        )

    deck_payload = get_student_deck_with_progress(user.user_id, subj.subject_id, ch.chapter_id)
    video_payload = get_chapter_video_for_student(user.user_id, subj.subject_id, ch.chapter_id)
    quiz_lock = get_active_quiz_lock(user.user_id)

    active_attempt = None
    last_submitted = None
    with get_db_connection() as conn:
        arow = conn.execute(
            """
            SELECT * FROM chapter_quiz_attempts
            WHERE student_id = ? AND chapter_id = ? AND status = 'in_progress'
            ORDER BY started_at DESC LIMIT 1
            """,
            (user.user_id, ch.chapter_id),
        ).fetchone()
        if arow:
            qs = json.loads(arow["questions_snapshot_json"])
            active_attempt = {
                "attempt_id": arow["attempt_id"],
                "subject_id": arow["subject_id"],
                "chapter_id": arow["chapter_id"],
                "deck_version": int(arow["deck_version"]),
                "status": "in_progress",
                "resumed": True,
                "questions": _strip_private_quiz_fields(qs),
                "answers": json.loads(arow["answers_json"] or "{}"),
                "started_at": arow["started_at"],
            }
        srow = conn.execute(
            """
            SELECT * FROM chapter_quiz_attempts
            WHERE student_id = ? AND chapter_id = ? AND status = 'submitted'
            ORDER BY submitted_at DESC LIMIT 1
            """,
            (user.user_id, ch.chapter_id),
        ).fetchone()
        if srow:
            last_submitted = _build_graded_result(srow)

    return {
        "subject": {
            "subject_id": subj.subject_id,
            "name": subj.name,
            "standard": subj.standard,
            "language": "mr" if subj.subject_id == "marathi" else "en",
        },
        "chapter": ch.model_dump(),
        "deck": deck_payload["deck"],
        "progress": deck_payload["progress"],
        "video": video_payload,
        "quiz_lock": quiz_lock or {"locked": False},
        "active_quiz_attempt": active_attempt,
        "last_quiz_result": last_submitted,
    }


@router.post("/api/std4/chapters/{chapter_id}/slides/view")
def track_slide_view(
    chapter_id: str,
    payload: SlideViewRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    if payload.subject_id=="history":
        raise HTTPException(409,"Use the current reader to mark scenes understood.")
    try:
        prog = record_slide_view(
            student_id=user.user_id,
            subject_id=payload.subject_id,
            chapter_id=chapter_id,
            slide_number=payload.slide_number,
            active_seconds_delta=payload.active_seconds_delta,
            deck_version=payload.deck_version,
            client_event_id=payload.client_event_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"progress": prog, "quiz_lock": get_active_quiz_lock(user.user_id) or {"locked": False}}


@router.post("/api/std4/chapters/{chapter_id}/video/track")
def track_chapter_video_watch(
    chapter_id: str,
    payload: VideoTrackRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    try:
        return record_video_watch_event(
            student_id=user.user_id,
            subject_id=payload.subject_id,
            chapter_id=chapter_id,
            video_id=payload.video_id,
            delta_seconds=payload.delta_seconds,
            position_seconds=payload.position_seconds,
            is_replay=payload.is_replay,
            client_event_id=payload.client_event_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/std4/chapters/{chapter_id}/video/report-broken")
def flag_broken_chapter_video(
    chapter_id: str,
    payload: BrokenVideoReportRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    try:
        return report_broken_chapter_video(payload.subject_id, chapter_id, reason=payload.reason)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/api/std4/chapters/{chapter_id}/quiz/start")
def start_chapter_quiz(
    chapter_id: str,
    payload: QuizStartRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    try:
        attempt = start_or_resume_quiz_attempt(
            student_id=user.user_id,
            subject_id=payload.subject_id,
            chapter_id=chapter_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"attempt": attempt, "quiz_lock": get_active_quiz_lock(user.user_id) or {"locked": False}}


@router.post("/api/std4/quiz-attempts/{attempt_id}/answer")
def save_chapter_quiz_answer(
    attempt_id: str,
    payload: QuizAnswerRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    try:
        return save_quiz_answer(
            student_id=user.user_id,
            attempt_id=attempt_id,
            question_index=payload.question_index,
            selected_index=payload.selected_index,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/std4/quiz-attempts/{attempt_id}/submit")
def submit_chapter_quiz(
    attempt_id: str,
    payload: QuizSubmitRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    try:
        return submit_quiz_attempt(
            student_id=user.user_id,
            attempt_id=attempt_id,
            answers=payload.answers,
            idempotency_key=payload.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/std4/quiz-attempts/{attempt_id}")
def get_chapter_quiz_attempt(
    attempt_id: str,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM chapter_quiz_attempts WHERE attempt_id = ? AND student_id = ?",
            (attempt_id, user.user_id),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Quiz attempt not found.")
    if row["status"] == "submitted":
        return _build_graded_result(row)
    qs = json.loads(row["questions_snapshot_json"])
    return {
        "attempt_id": row["attempt_id"],
        "subject_id": row["subject_id"],
        "chapter_id": row["chapter_id"],
        "deck_version": int(row["deck_version"]),
        "status": row["status"],
        "questions": _strip_private_quiz_fields(qs),
        "answers": json.loads(row["answers_json"] or "{}"),
        "started_at": row["started_at"],
    }


@router.get("/api/student/chat-lock")
def get_student_chat_lock(user: UserProfile = Depends(require_student)) -> dict[str, Any]:
    return get_active_quiz_lock(user.user_id) or {"locked": False}


@router.post("/api/std4/history/whole-book-thread")
def get_or_create_whole_book_history_thread(
    payload: WholeBookHistoryThreadRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    """
    Open or create the student's single canonical whole-book Standard IV History thread.
    Any row clicked passes launch_chapter_id strictly for analytics, never creating
    separate per-chapter threads or restricting chapter retrieval.
    """
    lock = get_active_quiz_lock(user.user_id)
    if lock:
        raise HTTPException(
            status_code=423,
            detail={"message": lock["message"], "quiz_lock": lock},
        )

    launch_cid = None
    if payload.launch_chapter_id:
        res = resolve_std4_chapter_id(payload.launch_chapter_id, "history")
        launch_cid = res[1] if res else payload.launch_chapter_id

    repo = get_conversation_repository()
    target_persona = payload.persona_id or "shivaji_maharaj"
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT conversation_id
            FROM conversations
            WHERE user_id = ? AND subject_id = 'history' AND chat_scope = 'subject'
              AND chapter_id IS NULL AND persona_id = ? AND COALESCE(standard, 4) = 4
              AND COALESCE(is_deleted, 0) = 0
            ORDER BY updated_at DESC
            LIMIT 1
            """,
            (user.user_id, target_persona),
        ).fetchone()

        if row:
            cid = row["conversation_id"]
            conn.execute(
                "UPDATE conversations SET launch_chapter_id = ? WHERE conversation_id = ?",
                (launch_cid, cid),
            )
            conn.commit()
            conv = repo.get_conversation(cid)
            conv["messages"] = repo.get_messages(cid)
            conv["reused"] = True
            return conv

    conv = repo.create_conversation(
        subject_id="history",
        chat_scope="subject",
        chapter_id=None,
        persona_id=payload.persona_id or "shivaji_maharaj",
        title="Ask History — Shivachhatrapati (Whole Book)",
        user_id=user.user_id,
        school_id=user.school_id,
        board_id=user.board_id or "maharashtra_ssc",
        mode="chat",
        language=user.preferred_language or "en",
        launch_chapter_id=launch_cid,
    )
    conv["messages"] = []
    conv["reused"] = False
    return conv


# ── Faculty Std IV Progress & Video Review Routes ─────────────────────────────


@router.get("/api/faculty/std4/progress")
def faculty_std4_progress(
    classroom_id: Optional[str] = None,
    student_id: Optional[str] = None,
    subject_id: Optional[str] = None,
    chapter_id: Optional[str] = None,
    completion_status: Optional[str] = None,
    faculty: UserProfile = Depends(require_faculty),
) -> dict[str, Any]:
    try:
        return get_faculty_std4_progress_report(
            actor=faculty,
            classroom_id=classroom_id,
            student_id=student_id,
            subject_id=subject_id,
            chapter_id=chapter_id,
            completion_status=completion_status,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@router.get("/api/faculty/std4/videos")
def faculty_list_std4_videos(
    subject_id: Optional[str] = None,
    only_unresolved: bool = False,
    faculty: UserProfile = Depends(require_faculty),
) -> dict[str, Any]:
    norm_sub = normalize_std4_subject_key(subject_id) if subject_id else None
    items = list_chapter_videos_for_faculty(subject_id=norm_sub, only_unresolved=only_unresolved)
    return {
        "videos": items,
        "total": len(items),
        "api_configured": is_youtube_api_configured(),
    }


@router.get("/api/faculty/std4/videos/search")
def faculty_search_std4_videos(
    subject_id: str,
    chapter_id: str,
    q: Optional[str] = None,
    faculty: UserProfile = Depends(require_faculty),
) -> dict[str, Any]:
    try:
        return search_youtube_candidates_for_chapter(subject_id, chapter_id, query_override=q)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.post("/api/faculty/std4/videos/{chapter_id}")
def faculty_assign_std4_video(
    chapter_id: str,
    payload: FacultySaveVideoRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict[str, Any]:
    try:
        saved = faculty_save_chapter_video(
            actor_user_id=faculty.user_id,
            subject_id=payload.subject_id,
            chapter_id=chapter_id,
            youtube_video_id=payload.youtube_video_id,
            review_status=payload.review_status,
            made_for_kids=payload.made_for_kids,
            title=payload.title,
            channel_title=payload.channel_title,
            educator_notes=payload.educator_notes,
            fallback_video_id=payload.fallback_video_id,
            verify_with_api=payload.verify_with_api,
        )
        return {"video": saved}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
