"""Canonical v2 API routes backed by SQLite + strict ownership & scope enforcement."""
from __future__ import annotations

import uuid
from backend.services.catalog import get_chapter
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.core.security import check_rate_limit
from backend.config import settings
from backend.database.connection import get_db_connection
from backend.repositories.conversation_repository import get_conversation_repository
from backend.schemas_v2 import (
    CanonicalChatRequest,
    CanonicalChatResponse,
    ScopeSpec,
    UserProfile,
)
from backend.services.auth_service import assert_conversation_access, require_student
from backend.services.catalog import get_subject
from backend.services.knowledge.chapter_context_cache import (
    ensure_chapter_embeddings_from_pdf,
    get_chapter_embedding_cache,
)
from backend.services.models.gateway import get_model_gateway
from backend.services.orchestrator import QuizLockError, get_orchestrator
from backend.services.persona_manager import get_persona_manager

router = APIRouter(prefix="/api/v2", tags=["Canonical v2"])


class RenameConversationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)


class LegacyThreadPayload(BaseModel):
    legacy_key: str
    subject_id: str
    chapter_id: Optional[str] = None
    persona_id: str
    title: Optional[str] = None
    messages: list[dict[str, Any]] = Field(default_factory=list)


class LegacyImportRequest(BaseModel):
    threads: list[LegacyThreadPayload] = Field(default_factory=list)


def _normalize_subject_id(raw: str) -> str:
    s = (raw or "").strip().lower()
    if s in ("math", "maths"):
        return "mathematics"
    if s in ("evs1", "evs_1", "evs-1"):
        return "evs1"
    if s in ("environmental_studies", "evs"):
        return "evs"
    return s


@router.get("/conversations")
def v2_list_conversations(
    subject_id: Optional[str] = None,
    chat_scope: Optional[str] = None,
    chapter_id: Optional[str] = None,
    mode: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    repo = get_conversation_repository()
    norm_sub = _normalize_subject_id(subject_id) if subject_id else None
    items = repo.list_conversations(
        subject_id=norm_sub,
        chat_scope=chat_scope.strip().lower() if chat_scope else None,
        chapter_id=chapter_id.strip() if chapter_id else None,
        limit=limit,
        user_id=user.user_id,
        mode=mode,
        search_query=q,
    )
    return {"conversations": items, "total": len(items)}


@router.get("/conversations/{conversation_id}")
def v2_get_conversation(
    conversation_id: str,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    repo = get_conversation_repository()
    conv = repo.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    assert_conversation_access(user, conv)
    conv["messages"] = repo.get_messages(conversation_id)
    if conv.get("chapter_id"):
        try:
            subj_obj = get_subject(conv["subject_id"])
            bundle, cache_hit = get_chapter_embedding_cache().get_or_load_chapter_embeddings(
                subject_id=conv["subject_id"],
                chapter_id=conv["chapter_id"],
                board_id=conv.get("board_id") or "maharashtra_ssc",
                standard=subj_obj.standard if subj_obj else None,
            )
            conv["chapter_context"] = bundle.status_dict(cache_hit=cache_hit)
        except Exception:
            conv["chapter_context"] = None
    return conv


class PreloadChapterRequest(BaseModel):
    subject_id: Optional[str] = None
    board_id: Optional[str] = "maharashtra_ssc"
    standard: Optional[int] = None
    force_reload: bool = False
    generate_if_missing: bool = True


def _canonical_shared_persona_id(subject_id: str) -> str:
    """Single canonical general_tutor persona shared by both chapter-wise and global subject chats."""
    sub = _normalize_subject_id(subject_id)
    dp = get_persona_manager().get_default_persona_for_subject(sub)
    return str((dp or {}).get("persona_id") or "english_tutor")


@router.get("/subjects/{subject_id}/canonical-persona")
def v2_get_canonical_subject_persona(
    subject_id: str,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    """Return the shared persona definition used by both chapter and dynamic subject chatbots."""
    sub = _normalize_subject_id(subject_id)
    subj_obj = get_subject(sub)
    if not subj_obj:
        raise HTTPException(status_code=404, detail=f"Subject not found: {subject_id}")
    pid = _canonical_shared_persona_id(sub)
    persona = get_persona_manager().get_persona(pid) or {}
    return {
        "subject_id": sub,
        "persona_id": pid,
        "display_name": persona.get("display_name", pid),
        "short_description": persona.get("short_description", ""),
    }


@router.post("/chapters/{chapter_id}/preload")
def v2_preload_chapter_embeddings(
    chapter_id: str,
    payload: PreloadChapterRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    """
    Ensure embeddings for ONE entire chapter:
    - If embeddings already exist in ChromaDB, ONLY loads them into cache (`action='loaded'`).
    - If missing and `generate_if_missing=True`, generates embeddings strictly from that chapter's PDF (`action='generated'`).
    """
    chapter = get_chapter(chapter_id.strip())
    if not chapter:
        raise HTTPException(status_code=404, detail=f"Chapter not found: {chapter_id}")
    sub_id = _normalize_subject_id(chapter.subject_id)
    if payload.subject_id and _normalize_subject_id(payload.subject_id) != sub_id:
        raise HTTPException(
            status_code=400,
            detail=f"Chapter '{chapter.chapter_id}' does not belong to subject '{payload.subject_id}'.",
        )
    subj_obj = get_subject(sub_id)
    if not subj_obj:
        raise HTTPException(status_code=404, detail=f"Subject not found: {sub_id}")
    if payload.board_id and payload.board_id != "maharashtra_ssc":
        raise HTTPException(status_code=403, detail="Unsupported board.")
    if payload.standard is not None and int(payload.standard) != int(subj_obj.standard):
        raise HTTPException(status_code=403, detail="Standard mismatch for requested chapter.")

    try:
        if payload.force_reload:
            get_chapter_embedding_cache().invalidate_chapter(sub_id, chapter.chapter_id)
        _, status = ensure_chapter_embeddings_from_pdf(
            subject_id=sub_id,
            chapter_id=chapter.chapter_id,
            board_id=payload.board_id or "maharashtra_ssc",
            standard=subj_obj.standard,
            generate_if_missing=payload.generate_if_missing,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Also count any approved classroom-scoped faculty resources for this student & chapter
    with get_db_connection() as conn:
        fac_res_count = int(
            conn.execute(
                """
                SELECT COUNT(*)
                FROM uploaded_resources ur
                JOIN classroom_enrollments ce ON ce.classroom_id = ur.classroom_id
                WHERE ce.student_id = ?
                  AND ur.subject_id = ?
                  AND ur.chapter_id = ?
                  AND ur.processing_status = 'indexed'
                  AND COALESCE(ur.review_status, 'pending') = 'approved'
                """,
                (user.user_id, sub_id, chapter.chapter_id),
            ).fetchone()[0]
        )

    status["faculty_chunk_count"] = fac_res_count
    status["chapter_title"] = chapter.title
    status["subject_name"] = subj_obj.name
    status["canonical_persona_id"] = _canonical_shared_persona_id(sub_id)
    return status


@router.patch("/conversations/{conversation_id}")
def v2_rename_conversation(
    conversation_id: str,
    payload: RenameConversationRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    repo = get_conversation_repository()
    conv = repo.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    assert_conversation_access(user, conv)
    ok = repo.update_title(conversation_id, payload.title, user_id=conv["user_id"])
    if not ok:
        raise HTTPException(status_code=400, detail="Could not rename conversation.")
    return {"status": "renamed", "conversation_id": conversation_id, "title": payload.title.strip()}


@router.delete("/conversations/{conversation_id}")
def v2_delete_conversation(
    conversation_id: str,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    repo = get_conversation_repository()
    conv = repo.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    assert_conversation_access(user, conv)
    repo.delete_conversation(conversation_id, user_id=conv["user_id"])
    return {"status": "deleted", "conversation_id": conversation_id}


@router.post("/conversations/import-legacy")
def v2_import_legacy_conversations(
    payload: LegacyImportRequest,
    user: UserProfile = Depends(require_student),
) -> dict[str, Any]:
    """Explicit opt-in import of browser localStorage threads into owned SQLite records."""
    repo = get_conversation_repository()
    pm = get_persona_manager()
    imported_count = 0
    now = datetime.now(timezone.utc).isoformat()

    with get_db_connection() as conn:
        for thread in payload.threads[:50]:
            already = conn.execute(
                "SELECT 1 FROM legacy_import_records WHERE user_id = ? AND legacy_key = ?",
                (user.user_id, thread.legacy_key),
            ).fetchone()
            if already:
                continue

            sub = _normalize_subject_id(thread.subject_id)
            subj_obj = get_subject(sub)
            if not subj_obj:
                continue
            scope = "chapter" if thread.chapter_id else "subject"
            approved, persona, _ = pm.validate_persona_for_scope(thread.persona_id,sub,thread.chapter_id)
            chapter = get_chapter(thread.chapter_id) if thread.chapter_id else None
            if not approved or (thread.chapter_id and (not chapter or chapter.subject_id != sub)):
                continue
            pid = persona["persona_id"] if persona else "maths_guide"

            conv = repo.create_conversation(
                subject_id=sub,
                chat_scope=scope,
                chapter_id=thread.chapter_id,
                persona_id=pid,
                title=thread.title or f"Imported {subj_obj.name} Chat",
                user_id=user.user_id,
                school_id=user.school_id,
                board_id=user.board_id or "maharashtra_ssc",
            )
            for m in thread.messages[:100]:
                role = "assistant" if m.get("role") == "assistant" else "user"
                text = str(m.get("content") or "").strip()
                if text:
                    repo.add_message(
                        conversation_id=conv["conversation_id"],
                        role=role,
                        content=text,
                        speaker_persona_id=pid if role == "assistant" else None,
                        citations=[],
                    )
            conn.execute(
                "INSERT INTO legacy_import_records (import_id, user_id, legacy_key, imported_conversations, created_at) VALUES (?, ?, ?, 1, ?)",
                (f"imp_{uuid.uuid4().hex[:10]}", user.user_id, thread.legacy_key, now),
            )
            conn.commit()
            imported_count += 1
        conn.commit()
    return {"status": "imported", "imported_count": imported_count}


@router.post("/chat", response_model=CanonicalChatResponse)
def v2_chat(
    req: CanonicalChatRequest,
    user: UserProfile = Depends(require_student),
) -> CanonicalChatResponse:
    """Canonical unified chat entrypoint backed by UnifiedOrchestrator (FTS5+Cosine, TaskPlan, SymPy, ModelGateway)."""
    check_rate_limit(f"chat:{user.user_id}", settings.rate_limit_chat_per_min)
    try:
        return get_orchestrator().process_turn(req=req, user=user)
    except QuizLockError as exc:
        raise HTTPException(423, detail={"message": str(exc), "quiz_lock": exc.lock_info})
    except BlockingIOError as exc:
        raise HTTPException(409, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/chat/stream")
def v2_chat_stream(
    req: CanonicalChatRequest,
    user: UserProfile = Depends(require_student),
):
    """Stream ONLY validated final response segments & typed blocks over SSE (never leaks thinking/raw JSON)."""
    import json
    check_rate_limit(f"chat:{user.user_id}", settings.rate_limit_chat_per_min)
    try:
        result = get_orchestrator().process_turn(req=req, user=user)
    except QuizLockError as exc:
        raise HTTPException(423, detail={"message": str(exc), "quiz_lock": exc.lock_info})
    except BlockingIOError as exc:
        raise HTTPException(409, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    def event_stream():
        text_block = next((b.payload.get("markdown", "") for b in result.blocks if b.type == "text"), "")
        for chunk in get_model_gateway().stream_safe_chunks(text_block, chunk_words=10):
            yield f"event: token\ndata: {json.dumps({'delta': chunk}, ensure_ascii=False)}\n\n"
        yield f"event: final\ndata: {result.model_dump_json()}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
