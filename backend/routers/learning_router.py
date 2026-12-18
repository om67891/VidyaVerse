"""Student Dashboard, Flashcards/Revision, Mastery, and Faculty Persona Discovery/Approval Routes."""
from __future__ import annotations

import json
import random
import re
from typing import Optional
from backend.database.connection import get_db_connection
from backend.services.catalog import get_chapter
from backend.services.quiz_service import get_quiz_service
from backend.services.knowledge.sanitizer import sanitize_evidence_text

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.schemas_v2 import UserProfile
from backend.services.auth_service import require_faculty, require_student
from backend.services.learning.persona_discovery import (
    create_persona_proposal,
    discover_candidate_personas,
    list_persona_proposals,
    review_persona_proposal,
)
from backend.services.learning.progress_service import (
    add_or_review_flashcard,
    get_student_dashboard_summary,
    record_lesson_progress,
    record_practice_attempt,
)
from backend.services.persona_manager import get_persona_manager

router = APIRouter(tags=["Learning & Personas"])


class FlashcardCreateRequest(BaseModel):
    subject_id: str
    chapter_id: Optional[str] = None
    term: str = Field(..., min_length=1, max_length=200)
    definition: str = Field(..., min_length=1, max_length=1000)


class FlashcardReviewRequest(BaseModel):
    quality: int = Field(..., ge=0, le=5)


class LessonProgressRequest(BaseModel):
    subject_id: str
    chapter_id: str
    completion_pct: float = Field(..., ge=0, le=100)
    explored_moments: list[str] = Field(default_factory=list)
    completed_objectives: list[str] = Field(default_factory=list)
    last_stage: str = ""


class PracticeRecordRequest(BaseModel):
    subject_id: str
    chapter_id: Optional[str] = None
    topic: str
    question_text: str
    student_answer: str
    is_correct: bool
    score: float = Field(..., ge=0, le=1)
    feedback: str = ""


class ProposePersonaRequest(BaseModel):
    subject_id: str
    candidate_name: str
    evidence: list[dict]


class ReviewPersonaRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected)$")
    short_description: Optional[str] = None
    relevant_chapter_ids: Optional[list[str]] = None


@router.get("/api/student/dashboard")
def student_dashboard(user: UserProfile = Depends(require_student)) -> dict:
    return get_student_dashboard_summary(user.user_id)


@router.post("/api/student/progress")
def save_progress(payload: LessonProgressRequest, user: UserProfile = Depends(require_student)) -> dict:
    return record_lesson_progress(
        student_id=user.user_id,
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
        completion_pct=payload.completion_pct,
        explored_moments=payload.explored_moments,
        completed_objectives=payload.completed_objectives,
        last_stage=payload.last_stage,
    )


@router.post("/api/student/practice")
def save_practice(payload: PracticeRecordRequest, user: UserProfile = Depends(require_student)) -> dict:
    return record_practice_attempt(
        student_id=user.user_id,
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
        topic=payload.topic,
        question_text=payload.question_text,
        student_answer=payload.student_answer,
        is_correct=payload.is_correct,
        score=payload.score,
        feedback=payload.feedback,
    )


@router.post("/api/student/flashcards")
def create_flashcard(payload: FlashcardCreateRequest, user: UserProfile = Depends(require_student)) -> dict:
    return add_or_review_flashcard(
        student_id=user.user_id,
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
        term=payload.term,
        definition=payload.definition,
    )


@router.post("/api/student/flashcards/{card_id}/review")
def review_flashcard(card_id: str, payload: FlashcardReviewRequest, user: UserProfile = Depends(require_student)) -> dict:
    try:
        return add_or_review_flashcard(
            student_id=user.user_id,
            subject_id="",
            term="",
            definition="",
            card_id=card_id,
            quality=payload.quality,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/api/personas/validate")
def validate_persona_scope(
    persona_id: Optional[str] = None,
    subject_id: str = "history",
    chapter_id: Optional[str] = None,
) -> dict:
    pm = get_persona_manager()
    ok, resolved, notice = pm.validate_persona_for_scope(persona_id, subject_id, chapter_id)
    return {
        "authorized": ok,
        "resolved_persona_id": resolved.get("persona_id"),
        "display_name": resolved.get("display_name"),
        "avatar_path": resolved.get("avatar_path"),
        "notice": notice,
    }


@router.get("/api/faculty/personas/discover")
def discover_personas(
    subject_id: str,
    limit: int = 8,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    return {"subject_id": subject_id, "candidates": discover_candidate_personas(subject_id, limit=limit)}


@router.post("/api/faculty/personas/propose")
def propose_persona(
    payload: ProposePersonaRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    try:
        return create_persona_proposal(
            actor_user_id=faculty.user_id,
            subject_id=payload.subject_id,
            candidate_name=payload.candidate_name,
            evidence=payload.evidence,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/faculty/personas/proposals")
def get_persona_proposals(
    subject_id: Optional[str] = None,
    status: Optional[str] = None,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    return {"proposals": list_persona_proposals(subject_id=subject_id, status=status)}


@router.post("/api/faculty/personas/proposals/{proposal_id}/review")
def review_proposal(
    proposal_id: str,
    payload: ReviewPersonaRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    try:
        return review_persona_proposal(
            proposal_id=proposal_id,
            decision=payload.decision,
            reviewer_user_id=faculty.user_id,
            short_description=payload.short_description,
            relevant_chapter_ids=payload.relevant_chapter_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

class RevisionAnswer(BaseModel):
    stage: str
    choice: str = Field(max_length=180)


def revision_items(chapter_id: str, user: UserProfile):
    if user.role != "student":
        raise HTTPException(403, "Student account required.")
    chapter = get_chapter(chapter_id)
    if not chapter:
        raise HTTPException(404, "Chapter unavailable.")
    with get_db_connection() as db:
        rows = db.execute("""
            SELECT tc.chunk_id, tc.content, tc.physical_page FROM textbook_chunks tc
            JOIN source_documents sd ON sd.source_id=tc.source_id
            WHERE tc.chapter_id=? AND tc.subject_id=? AND sd.approval_status='approved'
            AND sd.classroom_id IS NULL ORDER BY tc.physical_page,tc.chunk_index
        """, (chapter_id,chapter.subject_id)).fetchall()
        progress = db.execute("""SELECT explored_moments_json,last_stage FROM lesson_progress
            WHERE student_id=? AND subject_id=? AND chapter_id=?""",
            (user.user_id,chapter.subject_id,chapter_id)).fetchone()
    items = []
    for q in get_quiz_service().get_questions_for_chapter(chapter.subject_id,chapter_id):
        items.append(dict(stage=q.question_id,question=q.question,choices=q.options))
    seen = set()
    for row in rows:
        if len(items) >= 7: break
        if row["physical_page"] in seen: continue
        text = " ".join(sanitize_evidence_text(row["content"]).split())
        sentences = re.split(r"(?<=[.?!।])\s+", text)
        for pos, sentence in enumerate(sentences):
            if not 55 <= len(sentence) <= 195: continue
            words = list(dict.fromkeys(re.findall(r"[A-Za-z]{5,}|[\u0900-\u0963]{4,}", sentence)))
            if len(words)<3: continue
            key = max(words,key=len)
            choices = [key]+[w for w in words if w!=key][:3]
            random.Random(row["chunk_id"]).shuffle(choices)
            lead = sentences[pos-1] if pos else ""
            if not 32 <= len(lead) <= 240 or key.casefold() in lead.casefold():
                lead = ""
            items.append(dict(scene=lead,stage=row["chunk_id"], page=row["physical_page"],
                question=sentence.replace(key,"_____"), choices=choices, key=key, excerpt=sentence))
            seen.add(row["physical_page"])
            break
    return chapter, items, json.loads(progress[0]) if progress else [], progress[1] if progress else None


@router.get("/api/student/revision/{chapter_id}")
def get_revision(chapter_id: str, user: UserProfile = Depends(require_student)):
    _, items, visited, last = revision_items(chapter_id, user)
    return {"resume":last if last not in visited else None,"items":[{k:v for k,v in item.items() if k not in ("key","excerpt")} for item in items],
            "visited":[item["stage"] for item in items if item["stage"] in visited]}


@router.post("/api/student/revision/{chapter_id}")
def answer_revision(chapter_id: str, payload: RevisionAnswer, user: UserProfile = Depends(require_student)):
    chapter, items, visited, _ = revision_items(chapter_id,user)
    item = next((i for i in items if i["stage"]==payload.stage), None)
    if not item or payload.choice not in item["choices"]:
        raise HTTPException(400,"Invalid revision choice.")
    if "key" in item:
        correct = item["key"] == payload.choice
        explanation = item["excerpt"]
    else:
        graded = get_quiz_service().validate_answer(payload.stage,item["choices"].index(payload.choice))
        correct, explanation = graded.is_correct, graded.explanation
    record_practice_attempt(user.user_id,chapter.subject_id,chapter_id,chapter.title,item["question"],
                            payload.choice,correct,float(correct),explanation)
    done = [i["stage"] for i in items if i["stage"] in visited or (correct and i==item)]
    record_lesson_progress(user.user_id,chapter.subject_id,chapter_id,100*len(done)/len(items),done,done,payload.stage)
    return dict(correct=correct,explanation=explanation,visited=done)


class Recall(BaseModel):
    a: int = Field(ge=1,le=20)
    b: int = Field(ge=1,le=20)
    operation: str = Field(pattern="^(multiply|percent|decimal|compare)$")
    answer: str = Field(min_length=1,max_length=20)


@router.post("/api/student/recall")
def recall(payload: Recall,user: UserProfile = Depends(require_student)):
    if user.role != "student":
        raise HTTPException(403,"Student account required.")
    a,b = payload.a,payload.b
    question, expected = {
        "multiply": (f"{a} × {b}", a*b),
        "percent": (f"({a} ÷ {b}) × 100", round(100*a/b,2)),
        "decimal": (f"{a} ÷ {b}", round(a/b,2)),
        "compare": (f"{a}/{b} compared with 1", "<" if a<b else ">" if a>b else "="),
    }[payload.operation]
    try:
        ok = payload.answer.strip()==expected if isinstance(expected,str) else float(payload.answer.rstrip("%"))==expected
    except ValueError:
        ok = False
    explanation = f"{question} → {expected}"
    record_practice_attempt(user.user_id,"mathematics",None,payload.operation,question,payload.answer,ok,float(ok),explanation)
    return dict(correct=ok,explanation=explanation)
