"""
FastAPI backend for the Class 5 Educational Chatbot.

Start with:
    uvicorn backend.main:app --reload --port 8000
"""
from __future__ import annotations

import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import hashlib
import uuid
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Form, File, UploadFile, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware

from typing import Optional

from backend.config import settings
from backend.core.security import check_rate_limit
from backend.database.migrations import apply_pending_migrations
from backend.routers.assessment_router import router as assessment_router
from backend.routers.auth_router import router as auth_router
from backend.routers.faculty_router import router as faculty_router
from backend.routers.knowledge_router import router as knowledge_router
from backend.routers.learning_router import router as learning_router
from backend.routers.media_router import router as media_router
from backend.routers.standard4_router import router as standard4_router
from backend.routers.tts_router import router as tts_router
from backend.routers.v2_router import RenameConversationRequest, router as v2_router
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import (
    assert_conversation_access,
    require_admin,
    require_faculty,
    require_user,
)
from backend.schemas import (
    ChatRequest,
    ChatResponse,
    IndexRequest,
    IndexStatusResponse,
    SubjectSchema,
    ChapterSchema,
    PersonaSchema,
    HistoryActionRequest,
    HistoryAskRequest,
    CreateConversationRequest,
    SendMessageRequest,
    QuizValidateRequest,
    MathValidateRequest,
    UploadedResourceSchema,
    FacultyUploadResponse,
    FacultyReindexResponse,
    ProviderSwitchRequest,
    LLMProvidersResponse,
)
from backend.repositories.conversation_repository import get_conversation_repository
from backend.repositories.uploaded_resource_repository import get_uploaded_resource_repository
from backend.services.faculty_ingestion_service import get_faculty_ingestion_service
from backend.services.tutoring_service import get_tutoring_service, TutoringMessageRequest
from backend.services.learning_map_service import get_learning_map_service
from backend.services.glossary_service import get_glossary_service
from backend.services.quiz_service import get_quiz_service
from backend.services.math_validator import get_math_validator
from backend.services.persona_manager import get_persona_manager
from backend.services.catalog import (
    get_all_subjects,
    get_subject,
    get_chapter,
    get_personas,
)
from backend.services.indexing import get_chroma_collection, run_indexing
from backend.services.history_service import (
    get_or_create_session,
    build_session_response,
    process_lesson_action,
    handle_custom_question,
    HistorySessionState,
)
from backend.services.history_map import get_all_lessons
from backend.services.history_indexing import (
    get_history_collection,
    run_history_indexing,
)

app = FastAPI(
    title="VidyaVerse Learning Hub API",
    description="Role-secured persona tutoring, curriculum RAG, assessments, and faculty workspace API",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(faculty_router)
app.include_router(assessment_router)
app.include_router(knowledge_router)
app.include_router(learning_router)
app.include_router(media_router)
from backend.routers.reader import router as reader_router
app.include_router(reader_router)
app.include_router(standard4_router)
app.include_router(tts_router)
app.include_router(v2_router)


@app.on_event("startup")
async def on_startup():
    apply_pending_migrations()
    from backend.services.llm_provider import get_provider_status
    status = get_provider_status()
    print(f"[STARTUP] Active LLM Provider: {status.get('provider')} | Model: {status.get('model')} | Configured: {status.get('configured')}")


# ── Health ─────────────────────────────────────────────────────────────────────


@app.get("/api/health")
async def health():
    from backend.services.llm_provider import get_provider_status
    status = get_provider_status()
    return dict(status="ok", llm_provider="groq", active_model=status["model"], model=status["model"],
                provider_configured=status["configured"], model_available=status["model_available"],
                llm_ready=status["model_available"] is True, collection=settings.chroma_collection_name)


@app.get("/api/dev/llm-status")
def dev_llm_status(admin: UserProfile = Depends(require_admin)):
    """Admin-only diagnostics for LLM provider status without exposing API keys."""
    from backend.services.llm_provider import get_provider_status
    return get_provider_status()


@app.get("/api/llm/providers", response_model=LLMProvidersResponse)
def list_llm_providers(user: UserProfile = Depends(require_user)):
    """Return all available LLM providers and their non-secret configuration status."""
    from backend.services.llm_provider import (
        get_active_provider,
        get_active_model_name,
        get_provider_status,
        get_available_providers,
    )
    return {
        "active_provider": get_active_provider(),
        "active_model": get_active_model_name(),
        "provider_status": get_provider_status(),
        "providers": get_available_providers(),
    }


@app.get("/api/llm/usage")
def get_llm_usage_summary(user: UserProfile = Depends(require_user)):
    """Return non-secret daily LLM usage telemetry and demo quota reserve status."""
    from backend.services.models.gateway import get_model_gateway
    return get_model_gateway().get_usage_summary()


@app.post("/api/llm/provider")
def switch_llm_provider(req: ProviderSwitchRequest, admin: UserProfile = Depends(require_admin)):
    from backend.services.llm_provider import (
        set_active_provider,
        get_active_provider,
        get_active_model_name,
        get_provider_status,
        get_available_providers,
    )
    try:
        set_active_provider(req.provider)
        return {
            "status": "success",
            "message": f"Switched active provider to {req.provider}",
            "active_provider": get_active_provider(),
            "active_model": get_active_model_name(),
            "provider_status": get_provider_status(),
            "providers": get_available_providers(),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to switch provider: {e}")


# ── Subjects & Chapters ────────────────────────────────────────────────────────


@app.get("/api/subjects", response_model=list[SubjectSchema])
async def list_subjects():
    """Return all subjects with chapter availability."""
    return get_all_subjects()


@app.get("/api/subjects/{subject_id}", response_model=SubjectSchema)
async def get_subject_detail(subject_id: str):
    subject = get_subject(subject_id.upper())
    if subject is None:
        raise HTTPException(status_code=404, detail=f"Subject not found: {subject_id}")
    return subject


@app.get("/api/subjects/{subject_id}/chapters", response_model=list[ChapterSchema])
async def list_chapters(subject_id: str):
    subject = get_subject(subject_id.upper())
    if subject is None:
        raise HTTPException(status_code=404, detail=f"Subject not found: {subject_id}")
    return subject.chapters + subject.demo_chapters


@app.get("/api/chapters/{chapter_id}", response_model=ChapterSchema)
async def get_chapter_detail(chapter_id: str):
    chapter = get_chapter(chapter_id)
    if chapter is None:
        raise HTTPException(status_code=404, detail=f"Chapter not found: {chapter_id}")
    return chapter


# ── Personas ───────────────────────────────────────────────────────────────────


@app.get("/api/personas", response_model=list[PersonaSchema])
async def list_personas(subject_id: Optional[str] = None, chapter_id: Optional[str] = None):
    """Return registered personas from catalog, optionally filtered/prioritized by subject and chapter."""
    return get_personas(subject_id=subject_id, chapter_id=chapter_id)


@app.get("/api/personas/{persona_id}")
async def get_persona_details(persona_id: str):
    """Return full persona profile, boundaries, and teaching behavior."""
    from backend.services.persona_manager import get_persona_manager
    p = get_persona_manager().get_persona(persona_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Persona '{persona_id}' not found.")
    return p


# ── Chat ───────────────────────────────────────────────────────────────────────


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest, user: UserProfile = Depends(require_user)):
    """Process a chat message and return an AI-generated response."""
    check_rate_limit(f"chat:{user.user_id}", settings.rate_limit_chat_per_min)
    from backend.services.standard4.quiz_lock_service import get_active_quiz_lock
    lock = get_active_quiz_lock(user.user_id)
    if lock:
        raise HTTPException(status_code=423, detail={"message": lock["message"], "quiz_lock": lock})
    from backend.services.rag import process_chat

    # Check if chapter is standard chapter ID or subject-level chat
    clean_chap = request.chapter_id.strip()
    is_subject_chat = clean_chap.lower().endswith("_all") or clean_chap.lower() in (
        "subject",
        "all",
        "history",
        "mathematics",
        "english",
        "evs1",
        "evs",
        "environmental_studies",
        "geography",
        "science_1",
        "science_2",
        "hindi",
        "marathi",
    )

    if not is_subject_chat:
        chapter = get_chapter(clean_chap)
        if chapter is None:
            # Try upper case
            chapter = get_chapter(clean_chap.upper())
        if chapter is None:
            raise HTTPException(status_code=404, detail=f"Chapter not found: {request.chapter_id}")
        request = request.model_copy(update={"chapter_id": chapter.chapter_id})

    try:
        return process_chat(request, user=user)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")



# ── Indexing ───────────────────────────────────────────────────────────────────


@app.post("/api/index")
def trigger_index(request: IndexRequest, admin: UserProfile = Depends(require_admin)):
    """Admin-only indexing trigger."""
    if request.subject_id.upper() != "EVS":
        raise HTTPException(status_code=400, detail="Only EVS indexing is supported currently.")
    results = run_indexing(force=request.force)
    return {"results": results}


@app.get("/api/index/status", response_model=IndexStatusResponse)
def index_status(faculty: UserProfile = Depends(require_faculty)):
    """Return current indexing status from ChromaDB."""
    collection = get_chroma_collection()
    total = collection.count()

    indexed_ids: set[str] = set()
    if total > 0:
        results = collection.get(include=["metadatas"])
        indexed_ids = {m.get("chapter_id") for m in results["metadatas"] if m.get("chapter_id")}

    return IndexStatusResponse(
        collection_name=settings.chroma_collection_name,
        total_chunks=total,
        indexed_chapters=sorted(indexed_ids),
        status="ready" if total > 0 else "empty",
    )


# ── Faculty PDF Upload & Resource Management ──────────────────────────────────


@app.post("/api/faculty/upload", response_model=FacultyUploadResponse)
async def upload_faculty_pdf(
    background_tasks: BackgroundTasks,
    subject_id: str = Form(...),
    class_number: int = Form(...),
    chapter_number: int = Form(...),
    chapter_name: str = Form(...),
    classroom_id: Optional[str] = Form(None),
    board_id: str = Form("maharashtra_ssc"),
    file: UploadFile = File(...),
    background: bool = Form(True),
    faculty: UserProfile = Depends(require_faculty),
):
    check_rate_limit(f"upload:{faculty.user_id}", settings.rate_limit_upload_per_min)
    if classroom_id:
        from backend.services.auth_service import assert_classroom_access
        assert_classroom_access(faculty, classroom_id)
    """
    Upload and index a faculty PDF textbook, notes, or learning material.
    Validates file format, saves safely to local storage, and runs local E5 embedding pipeline.
    """
    svc = get_faculty_ingestion_service()
    repo = get_uploaded_resource_repository()

    # Read binary content safely
    try:
        content = await file.read(settings.max_upload_size_bytes + 1)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read uploaded file: {e}")

    # Validate
    is_valid, err_msg = svc.validate_upload_request(
        subject_id=subject_id,
        class_number=class_number,
        chapter_number=chapter_number,
        chapter_name=chapter_name,
        filename=file.filename or "document.pdf",
        file_bytes=content,
    )
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    book = get_subject(subject_id)
    if not book or book.standard != class_number or board_id != "maharashtra_ssc":
        raise HTTPException(400, "Choose an installed subject and standard.")
    if file.content_type != "application/pdf" or Path(file.filename or "").name != file.filename:
        raise HTTPException(400, "Invalid PDF name or type.")
    # Generate canonical resource_id and chapter_id
    res_id = f"res_{uuid.uuid4().hex[:12]}"
    chap_id = svc.generate_canonical_chapter_id(
        subject_id=subject_id,
        class_number=class_number,
        chapter_number=chapter_number,
    )

    chap_id = next((ch.chapter_id for ch in book.chapters if ch.chapter_number == chapter_number), chap_id)
    # Save to disk safely
    try:
        stored_path = svc.save_pdf_to_disk(
            resource_id=res_id,
            subject_id=subject_id,
            class_number=class_number,
            chapter_number=chapter_number,
            chapter_name=chapter_name,
            original_filename=file.filename or "document.pdf",
            file_bytes=content,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save PDF to disk: {e}")

    # Calculate sha256 and check duplicate in same classroom
    file_hash = hashlib.sha256(content).hexdigest()
    dup = repo.find_by_hash(file_hash, classroom_id=classroom_id)
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate document already uploaded as '{dup['original_filename']}' ({dup['resource_id']}).",
        )

    # Create SQLite record with review_status='pending' (requires faculty/admin approval before student visibility)
    resource = repo.create_resource(
        resource_id=res_id,
        subject_id=subject_id,
        class_number=class_number,
        chapter_id=chap_id,
        chapter_number=chapter_number,
        chapter_name=chapter_name,
        original_filename=file.filename or "document.pdf",
        stored_path=str(stored_path),
        file_hash=file_hash,
        file_size_bytes=len(content),
        processing_status="uploaded",
        uploaded_by=faculty.user_id,
        classroom_id=classroom_id,
        board_id=board_id,
        review_status="pending",
    )

    if background:
        # Ingest in background task
        background_tasks.add_task(
            svc.ingest_pdf,
            resource_id=res_id,
            pdf_path=stored_path,
            subject_id=subject_id,
            class_number=class_number,
            chapter_id=chap_id,
            chapter_number=chapter_number,
            chapter_name=chapter_name,
            original_filename=file.filename or "document.pdf",
        )
        return FacultyUploadResponse(
            status="processing",
            message="PDF uploaded successfully. Processing text extraction and generating embeddings...",
            resource=UploadedResourceSchema(**resource),
        )
    else:
        # Synchronous ingestion
        try:
            svc.ingest_pdf(
                resource_id=res_id,
                pdf_path=stored_path,
                subject_id=subject_id,
                class_number=class_number,
                chapter_id=chap_id,
                chapter_number=chapter_number,
                chapter_name=chapter_name,
                original_filename=file.filename or "document.pdf",
            )
            updated = repo.get_resource(res_id)
            return FacultyUploadResponse(
                status="indexed",
                message="PDF uploaded and indexed successfully into local vector store.",
                resource=UploadedResourceSchema(**(updated or resource)),
            )
        except Exception as e:
            updated = repo.get_resource(res_id)
            return FacultyUploadResponse(
                status="failed",
                message=f"Ingestion failed: {e}",
                resource=UploadedResourceSchema(**(updated or resource)),
            )


@app.get("/api/faculty/uploads/{resource_id}", response_model=UploadedResourceSchema)
def get_uploaded_resource_status(resource_id: str, faculty: UserProfile = Depends(require_faculty)):
    """Retrieve indexing status and metadata of an uploaded resource."""
    repo = get_uploaded_resource_repository()
    res = repo.get_resource(resource_id)
    if not res:
        raise HTTPException(status_code=404, detail=f"Uploaded resource '{resource_id}' not found.")
    if res.get("uploaded_by") != faculty.user_id and not faculty.is_admin:
        raise HTTPException(403, "This resource belongs to another teacher.")
    return UploadedResourceSchema(**res)


@app.get("/api/faculty/uploads", response_model=list[UploadedResourceSchema])
def list_uploaded_resources(
    subject_id: Optional[str] = None,
    class_number: Optional[int] = None,
    status: Optional[str] = None,
    faculty: UserProfile = Depends(require_faculty),
):
    """List all faculty uploaded resources with optional filtering."""
    repo = get_uploaded_resource_repository()
    resources = repo.list_resources(
        subject_id=subject_id,
        class_number=class_number,
        status=status,
    )
    return [UploadedResourceSchema(**r) for r in resources if faculty.is_admin or r.get("uploaded_by") == faculty.user_id]


@app.delete("/api/faculty/uploads/{resource_id}")
def delete_uploaded_resource(resource_id: str, faculty: UserProfile = Depends(require_faculty)):
    """Delete an uploaded PDF, its ChromaDB vectors, and metadata."""
    svc = get_faculty_ingestion_service()
    get_uploaded_resource_status(resource_id, faculty)
    deleted = svc.delete_resource_and_vectors(resource_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Uploaded resource '{resource_id}' not found.")
    return {"status": "deleted", "resource_id": resource_id}


@app.post("/api/faculty/uploads/{resource_id}/reindex", response_model=FacultyReindexResponse)
def reindex_uploaded_resource(resource_id: str, faculty: UserProfile = Depends(require_faculty)):
    """Re-index an existing uploaded PDF safely without duplicate vectors."""
    repo = get_uploaded_resource_repository()
    svc = get_faculty_ingestion_service()

    res = repo.get_resource(resource_id)
    if not res:
        raise HTTPException(status_code=404, detail=f"Uploaded resource '{resource_id}' not found.")

    get_uploaded_resource_status(resource_id, faculty)
    p = Path(res["stored_path"])
    if not p.exists():
        raise HTTPException(status_code=400, detail="Stored PDF file no longer exists on disk.")

    try:
        result = svc.ingest_pdf(
            resource_id=res["resource_id"],
            pdf_path=p,
            subject_id=res["subject_id"],
            class_number=res["class_number"],
            chapter_id=res["chapter_id"],
            chapter_number=res["chapter_number"],
            chapter_name=res["chapter_name"],
            original_filename=res["original_filename"],
        )
        return FacultyReindexResponse(
            status="indexed",
            message="Resource reindexed successfully.",
            resource_id=resource_id,
            chunk_count=result.get("chunks", 0),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reindexing failed: {e}")


# ── History Prototype Endpoints ───────────────────────────────────────────────


_history_private = {"quiz":{"correct_index","explanation"},
                    "messages":{"__all__":{"quiz":{"correct_index","explanation"}}}}


@app.get("/api/history/session/start", response_model=HistorySessionState, response_model_exclude=_history_private)
def start_history_session(session_id: Optional[str] = None, user: UserProfile = Depends(require_user)):
    """Start or resume a SQLite-persisted guided interactive History session."""
    session = get_or_create_session(session_id, user_id=user.user_id)
    return build_session_response(session)


@app.post("/api/history/action", response_model=HistorySessionState, response_model_exclude=_history_private)
def history_action(request: HistoryActionRequest, user: UserProfile = Depends(require_user)):
    """Handle student choice clicks, quiz answers, and lesson transitions."""
    return process_lesson_action(
        session_id=request.session_id,
        action={
            "action_type": request.action_type,
            "choice_id": request.choice_id,
            "selected_index": request.selected_index,
            "lesson_id": request.lesson_id,
        },
        user_id=user.user_id,
    )


@app.post("/api/history/ask", response_model=HistorySessionState, response_model_exclude=_history_private)
def history_ask(request: HistoryAskRequest, user: UserProfile = Depends(require_user)):
    """
    Handle custom questions at any point without erasing ongoing lesson progression.
    """
    from backend.services.standard4.quiz_lock_service import get_active_quiz_lock
    lock = get_active_quiz_lock(user.user_id)
    if lock:
        raise HTTPException(status_code=423, detail={"message": lock["message"], "quiz_lock": lock})
    return handle_custom_question(
        session_id=request.session_id,
        question=request.question,
        user_id=user.user_id,
    )


@app.get("/api/history/map")
def history_learning_map(user: UserProfile = Depends(require_user)):
    """Return the structured 18-lesson curriculum map derived from History.pdf."""
    return [lesson.model_dump(exclude={"knowledge_check","stages"}) for lesson in get_all_lessons()]


@app.get("/api/history/status")
def history_indexing_status(faculty: UserProfile = Depends(require_faculty)):
    """Return status of the dedicated history_master ChromaDB collection."""
    collection = get_history_collection()
    count = collection.count()
    return {
        "collection_name": settings.history_collection_name,
        "total_chunks": count,
        "pdf_path": str(settings.history_pdf_path),
        "pdf_exists": settings.history_pdf_path.exists(),
        "status": "ready" if count > 0 else "empty",
    }


@app.post("/api/history/index")
def history_index_trigger(force: bool = False, admin: UserProfile = Depends(require_admin)):
    """Trigger indexing of the master History textbook."""
    result = run_history_indexing(force=force)
    return result


# ── Development Diagnostics ───────────────────────────────────────────────────


@app.get("/api/dev/diagnostics")
def dev_diagnostics(
    chapter_id: str = "EVS_CH01",
    query: str = "What is history?",
    admin: UserProfile = Depends(require_admin),
):
    """
    Development-only endpoint to inspect RAG pipeline internals:
    selected chapter, indexed chunks, retrieval distances, citations, filter verification.
    """
    from backend.services.rag import get_diagnostics
    return get_diagnostics(chapter_id.upper(), query)


# ── Part 04: Persistent Conversations Endpoints ──────────────────────────────


@app.post("/api/conversations")
def create_conversation(req: CreateConversationRequest, user: UserProfile = Depends(require_user)):
    """
    Create a new persistent conversation owned by the authenticated user with strictly locked persona, subject, and scope.
    """
    repo = get_conversation_repository()
    pm = get_persona_manager()

    # Validate persona
    persona = pm.get_persona(req.persona_id)
    if not persona:
        raise HTTPException(status_code=400, detail=f"Persona '{req.persona_id}' is not registered.")

    # Validate subject against registered subjects catalog
    norm_sub = req.subject_id.strip().lower()
    if norm_sub in ("math", "maths"):
        norm_sub = "mathematics"
    elif norm_sub == "environmental_studies":
        norm_sub = "evs"
    if not get_subject(norm_sub):
        raise HTTPException(status_code=400, detail=f"Invalid subject '{req.subject_id}'.")

    # Scope validation
    scope = req.chat_scope.strip().lower()
    if scope not in ("subject", "chapter"):
        raise HTTPException(status_code=400, detail=f"Invalid chat scope '{req.chat_scope}'. Must be 'subject' or 'chapter'.")

    actual_chap_id = None
    if scope == "chapter":
        if not req.chapter_id:
            raise HTTPException(status_code=400, detail="chapter_id is required when chat_scope is 'chapter'.")
        actual_chap_id = req.chapter_id.strip()
        if persona.get("persona_type") == "historical_or_chapter_character":
            rel = persona.get("relevant_chapter_ids") or []
            if rel and actual_chap_id not in rel:
                raise HTTPException(
                    status_code=403,
                    detail=f"Persona '{persona['persona_id']}' is not authorized for chapter '{actual_chap_id}'.",
                )

    valid, _, _ = pm.validate_persona_for_scope(req.persona_id, norm_sub, actual_chap_id)
    chapter = get_chapter(actual_chap_id) if actual_chap_id else None
    if not valid or (actual_chap_id and (not chapter or chapter.subject_id != norm_sub)):
        raise HTTPException(status_code=403, detail="Invalid guide or chapter.")
    conv = repo.create_conversation(
        subject_id=norm_sub,
        chat_scope=scope,
        chapter_id=actual_chap_id,
        persona_id=persona["persona_id"],
        title=req.title,
        user_id=user.user_id,
        school_id=user.school_id,
        board_id=user.board_id or "maharashtra_ssc",
        standard=get_subject(norm_sub).standard,
        language=user.preferred_language,
    )
    return conv


@app.get("/api/conversations")
def list_conversations(
    subject_id: Optional[str] = None,
    chat_scope: Optional[str] = None,
    chapter_id: Optional[str] = None,
    limit: int = 50,
    user: UserProfile = Depends(require_user),
):
    """
    List conversations belonging strictly to the authenticated user.
    """
    repo = get_conversation_repository()
    norm_sub = subject_id.strip().lower() if subject_id else None
    if norm_sub in ("math", "maths"):
        norm_sub = "mathematics"
    elif norm_sub == "environmental_studies":
        norm_sub = "evs"

    return repo.list_conversations(
        subject_id=norm_sub,
        chat_scope=chat_scope.strip().lower() if chat_scope else None,
        chapter_id=chapter_id.strip() if chapter_id else None,
        limit=limit,
        user_id=user.user_id,
    )


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: str, user: UserProfile = Depends(require_user)):
    """Retrieve full conversation details, stored messages, and learning progress (ownership-checked)."""
    repo = get_conversation_repository()
    conv = repo.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
    assert_conversation_access(user, conv)
    messages = repo.get_messages(conversation_id)
    conv["messages"] = messages
    return conv


@app.patch("/api/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, req: RenameConversationRequest, user: UserProfile = Depends(require_user)):
    """Rename an owned conversation."""
    repo = get_conversation_repository()
    conv = repo.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
    assert_conversation_access(user, conv)
    repo.update_title(conversation_id, req.title, user_id=conv["user_id"])
    return {"status": "renamed", "conversation_id": conversation_id, "title": req.title.strip()}


@app.post("/api/conversations/{conversation_id}/messages")
def send_message_to_conversation(conversation_id: str, req: SendMessageRequest, user: UserProfile = Depends(require_user)):
    """
    Send a message or execute an interactive choice within an existing owned conversation.
    """
    check_rate_limit(f"chat:{user.user_id}", settings.rate_limit_chat_per_min)
    repo = get_conversation_repository()
    conv = repo.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
    assert_conversation_access(user, conv)
    ts = get_tutoring_service()
    try:
        resp = ts.process_message(
            TutoringMessageRequest(
                conversation_id=conversation_id,
                message=req.message,
                action_payload=req.action_payload,
                response_mode=req.response_mode,
                question_format=req.question_format,
            )
        )
        return resp
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal tutoring error: {e}")


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, user: UserProfile = Depends(require_user)):
    """Delete a specific owned conversation."""
    repo = get_conversation_repository()
    conv = repo.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation '{conversation_id}' not found.")
    assert_conversation_access(user, conv)
    repo.delete_conversation(conversation_id, user_id=conv["user_id"])
    return {"status": "deleted", "conversation_id": conversation_id}


# ── Learning Maps & Moments ───────────────────────────────────────────────────


@app.get("/api/learning-map/{subject_id}/{chapter_id}")
async def get_chapter_learning_map(subject_id: str, chapter_id: str):
    """Return the structured learning map, objectives, key facts, and moments for a chapter."""
    lms = get_learning_map_service()
    ch_map = lms.get_chapter_map(subject_id, chapter_id)
    if not ch_map:
        raise HTTPException(status_code=404, detail=f"Learning map not found for {subject_id} / {chapter_id}")
    return ch_map


# ── Glossary & Definitions ─────────────────────────────────────────────────────


@app.get("/api/glossary/{subject_id}")
async def list_glossary_terms(subject_id: str, chapter_id: Optional[str] = None):
    """Return chapter-specific glossary terms with child-friendly and detailed definitions."""
    gs = get_glossary_service()
    return gs.get_terms_for_chapter(subject_id, chapter_id)


# ── Interactive Quizzes ────────────────────────────────────────────────────────


@app.get("/api/quiz/{subject_id}/{chapter_id}")
async def get_chapter_quiz(subject_id: str, chapter_id: str):
    """Return student-safe quiz questions without exposing the private correct answer keys."""
    qs = get_quiz_service()
    questions = qs.get_questions_for_chapter(subject_id, chapter_id)
    return questions


@app.post("/api/quiz/validate")
async def validate_quiz_answer(req: QuizValidateRequest):
    """Deterministically validates a student's quiz answer and returns constructive feedback."""
    qs = get_quiz_service()
    res = qs.validate_answer(req.question_id, req.selected_index)
    if not res:
        raise HTTPException(status_code=404, detail=f"Question '{req.question_id}' not found.")
    return res


# ── Deterministic Mathematical Validation ──────────────────────────────────────


@app.post("/api/math/validate")
async def validate_math_calculation(req: MathValidateRequest):
    """
    Deterministic mathematical calculation and validation engine for Std X Mathematics.
    Supports Pythagoras, 30-60-90, coordinate geometry, trigonometry, and mensuration.
    """
    mv = get_math_validator()
    op = req.operation.lower().strip()
    p = req.params

    if op == "pythagoras":
        return mv.solve_pythagoras(a=p.get("a"), b=p.get("b"), c=p.get("c"))
    elif op == "30_60_90":
        hyp = p.get("hypotenuse")
        if hyp is None:
            raise HTTPException(status_code=400, detail="hypotenuse is required for 30_60_90 calculation.")
        return mv.solve_30_60_90(hyp)
    elif op == "geometric_mean":
        return mv.solve_geometric_mean(p.get("seg1", 0), p.get("seg2", 0))
    elif op == "apollonius":
        return mv.solve_apollonius(p.get("ab", 0), p.get("ac", 0), p.get("bm", 0))
    elif op == "distance":
        return mv.coordinate_distance(p.get("x1", 0), p.get("y1", 0), p.get("x2", 0), p.get("y2", 0))
    elif op == "midpoint":
        return mv.coordinate_midpoint(p.get("x1", 0), p.get("y1", 0), p.get("x2", 0), p.get("y2", 0))
    elif op == "slope":
        return mv.coordinate_slope(p.get("x1", 0), p.get("y1", 0), p.get("x2", 0), p.get("y2", 0))
    elif op == "trig":
        return mv.trig_standard_value(p.get("func", "sin"), p.get("angle", 30))
    elif op == "cylinder":
        return mv.mensuration_cylinder(p.get("r", 0), p.get("h", 0))
    elif op == "cone":
        return mv.mensuration_cone(p.get("r", 0), p.get("h", 0))
    elif op == "sphere":
        return mv.mensuration_sphere(p.get("r", 0))
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported math operation: {op}")



