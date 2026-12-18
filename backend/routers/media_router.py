"""Authenticated multimodal attachments, media capabilities, generated asset downloads, and media jobs router."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.config import settings
from backend.core.security import safe_path_within
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import require_user
from backend.services.media.attachment_service import get_attachment_for_user, upload_and_extract_attachment
from backend.services.media.media_jobs_service import (
    cancel_media_job,
    enqueue_or_replay_media_job,
    get_media_capabilities,
    list_media_jobs_for_user,
)

router = APIRouter(tags=["Media & Multimodal"])


class MediaJobCreateRequest(BaseModel):
    job_type: str = Field(..., pattern="^(image_gen|video_narrated|video_gen|tts)$")
    prompt_or_spec: str = Field(..., min_length=2, max_length=1000)
    conversation_id: Optional[str] = None


@router.get("/api/media/capabilities")
def api_media_capabilities(user: UserProfile = Depends(require_user)) -> dict:
    return get_media_capabilities()


@router.post("/api/attachments/upload")
async def api_upload_attachment(
    file: UploadFile = File(...),
    conversation_id: Optional[str] = Form(None),
    user: UserProfile = Depends(require_user),
) -> dict:
    content = await file.read(10 * 1024 * 1024 + 1)
    try:
        return upload_and_extract_attachment(
            user=user,
            filename=file.filename or "worksheet.png",
            mime_type=file.content_type or "application/octet-stream",
            file_bytes=content,
            conversation_id=conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/attachments/{attachment_id}")
def api_get_attachment(attachment_id: str, user: UserProfile = Depends(require_user)) -> dict:
    try:
        return get_attachment_for_user(user, attachment_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@router.post("/api/media/jobs")
def api_enqueue_media_job(payload: MediaJobCreateRequest, user: UserProfile = Depends(require_user)) -> dict:
    try:
        return enqueue_or_replay_media_job(
            user=user,
            job_type=payload.job_type,
            prompt_or_spec=payload.prompt_or_spec,
            conversation_id=payload.conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/media/jobs")
def api_list_media_jobs(user: UserProfile = Depends(require_user)) -> dict:
    return {"jobs": list_media_jobs_for_user(user)}


@router.post("/api/media/jobs/{job_id}/cancel")
def api_cancel_media_job(job_id: str, user: UserProfile = Depends(require_user)) -> dict:
    try:
        return cancel_media_job(user, job_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Media job not found.")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@router.get("/api/media/assets/{filename}")
def api_serve_generated_asset(filename: str, user: UserProfile = Depends(require_user)):
    out_dir = settings.media_dir / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = safe_path_within(out_dir, filename)
    from backend.database.connection import get_db_connection
    with get_db_connection() as conn:
        owner = conn.execute("SELECT 1 FROM media_jobs WHERE asset_path=? AND user_id=?", (f"/api/media/assets/{filename}", user.user_id)).fetchone()
    if not owner or not target.is_file():
        raise HTTPException(status_code=404, detail="Asset not found.")
    return FileResponse(target)
