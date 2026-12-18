"""Faculty Classroom Management, Syllabus Planner, Analytics + CSV Export, Feedback, and Teaching Assistant Routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from backend.schemas_v2 import UserProfile
from backend.services.auth_service import assert_classroom_access, require_faculty
from backend.services.classroom.classroom_service import (
    create_classroom,
    enroll_student_in_classroom,
    export_classroom_analytics_csv,
    get_classroom_analytics,
    get_classroom_roster,
    list_syllabus_schedules,
    post_announcement,
    send_teacher_feedback,
    upsert_syllabus_schedule,
)
from backend.services.knowledge.hybrid_retriever import get_hybrid_retriever
from backend.services.models.gateway import ModelGatewayError, get_model_gateway

router = APIRouter(prefix="/api/faculty", tags=["Faculty Workspace"])


class CreateClassroomRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    standard: int = Field(..., ge=1, le=12)
    board_id: str = "maharashtra_ssc"
    section: str = "A"


class EnrollStudentRequest(BaseModel):
    student_username_or_id: str
    roll_number: str = ""


class SyllabusScheduleRequest(BaseModel):
    subject_id: str
    chapter_id: str
    status: str = Field("planned", pattern="^(planned|in_progress|completed)$")
    target_date: Optional[str] = None
    notes: str = ""


class FeedbackRequest(BaseModel):
    student_id: str
    subject_id: Optional[str] = None
    message: str = Field(..., min_length=2, max_length=1000)


class AnnouncementRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    body: str = Field(..., min_length=2, max_length=2000)


class TeachingAssistantRequest(BaseModel):
    task: str = Field(..., pattern="^(lesson_plan|worksheet|concept_summary|exam_questions)$")
    subject_id: str
    chapter_id: Optional[str] = None
    prompt_note: str = ""


@router.post("/classrooms")
def api_create_classroom(payload: CreateClassroomRequest, faculty: UserProfile = Depends(require_faculty)) -> dict:
    return create_classroom(faculty, payload.name, payload.standard, payload.board_id, payload.section)


@router.get("/classrooms/{classroom_id}/roster")
def api_classroom_roster(classroom_id: str, faculty: UserProfile = Depends(require_faculty)) -> dict:
    return {"classroom_id": classroom_id, "students": get_classroom_roster(faculty, classroom_id)}


@router.post("/classrooms/{classroom_id}/enroll")
def api_enroll_student(
    classroom_id: str,
    payload: EnrollStudentRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    try:
        return enroll_student_in_classroom(faculty, classroom_id, payload.student_username_or_id, payload.roll_number)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/classrooms/{classroom_id}/syllabus")
def api_list_syllabus(classroom_id: str, faculty: UserProfile = Depends(require_faculty)) -> dict:
    return {"classroom_id": classroom_id, "schedules": list_syllabus_schedules(faculty, classroom_id)}


@router.post("/classrooms/{classroom_id}/syllabus")
def api_upsert_syllabus(
    classroom_id: str,
    payload: SyllabusScheduleRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    return upsert_syllabus_schedule(
        faculty, classroom_id, payload.subject_id, payload.chapter_id, payload.status, payload.target_date, payload.notes
    )


@router.post("/classrooms/{classroom_id}/feedback")
def api_send_feedback(
    classroom_id: str,
    payload: FeedbackRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    try:
        return send_teacher_feedback(faculty, classroom_id, payload.student_id, payload.message, payload.subject_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/classrooms/{classroom_id}/announcements")
def api_post_announcement(
    classroom_id: str,
    payload: AnnouncementRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    return post_announcement(faculty, classroom_id, payload.title, payload.body)


@router.get("/classrooms/{classroom_id}/analytics")
def api_classroom_analytics(classroom_id: str, faculty: UserProfile = Depends(require_faculty)) -> dict:
    return get_classroom_analytics(faculty, classroom_id)


@router.get("/classrooms/{classroom_id}/analytics/export")
def api_export_analytics_csv(classroom_id: str, faculty: UserProfile = Depends(require_faculty)):
    csv_body = export_classroom_analytics_csv(faculty, classroom_id)
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="analytics_{classroom_id}.csv"'},
    )


@router.post("/teaching-assistant")
def api_teaching_assistant(payload: TeachingAssistantRequest, faculty: UserProfile = Depends(require_faculty)) -> dict:
    """Curriculum-grounded AI Teaching Assistant drafting lesson plans/worksheets for faculty review."""
    rag = get_hybrid_retriever().retrieve(
        query=payload.prompt_note or f"{payload.task} {payload.subject_id} overview key concepts",
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
        top_k=5,
    )
    snippets = "\n".join(f"- [{c.title}] {c.snippet}" for c in rag["citations"])
    prompt = [
        {
            "role": "system",
            "content": "You are VidyaVerse Faculty Teaching Assistant. Draft a clear, classroom-ready teaching artifact grounded strictly in the retrieved curriculum snippets.",
        },
        {
            "role": "user",
            "content": f"Task: {payload.task}\nSubject: {payload.subject_id}\nChapter: {payload.chapter_id or 'Subject-wide'}\nNotes: {payload.prompt_note}\n\nCurriculum Evidence:\n{snippets}",
        },
    ]
    try:
        resp = get_model_gateway().generate(prompt, temperature=0.3, max_tokens=1100, user_id=faculty.user_id, role=faculty.role)
        from backend.services.orchestrator import _learner_text
        draft = _learner_text(resp.content)
        if not draft:
            raise HTTPException(502,"Could not validate the draft. Please retry.")
        provider_used = resp.provider
    except ModelGatewayError as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    return {
        "task": payload.task,
        "draft": draft,
        "provider": provider_used,
        "citations": [c.model_dump() for c in rag["citations"]],
    }
