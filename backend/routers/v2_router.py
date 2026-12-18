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
from backend.services.models.gateway import get_model_gateway
from backend.services.orchestrator import get_orchestrator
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
    return conv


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
            pid = persona["persona_id"] if persona else "aryabhata"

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
    except BlockingIOError as exc:
        raise HTTPException(409, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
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
