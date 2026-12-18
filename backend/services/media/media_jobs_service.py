"""Local media job status and storyboard support."""
from __future__ import annotations

import base64
import hashlib
import json
import shutil
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from backend.config import settings
from backend.core.security import sanitize_log_text
from backend.database.connection import get_db_connection
from backend.schemas_v2 import UserProfile


def get_media_capabilities() -> dict[str, Any]:
    return {
        "offline_strict_mode": settings.offline_strict_mode,
        "vision_ocr": {"pdf_text": True, "tesseract_ocr": bool(shutil.which("tesseract"))},
        "image_generation": {"enabled": False, "reason": "External media disabled."},
        "narrated_video": {"storyboard_captions": True, "ffmpeg_render": False, "generative_video": False},
        "speech": {
            "languages": ["en", "hi", "mr"],
            "browser_web_speech": True,
        },
    }


def enqueue_or_replay_media_job(
    user: UserProfile,
    job_type: str,
    prompt_or_spec: str,
    conversation_id: Optional[str] = None,
) -> dict[str, Any]:
    if job_type not in ("image_gen", "video_narrated", "video_gen", "tts"):
        raise ValueError(f"Unsupported media job type '{job_type}'.")

    clean_prompt = (prompt_or_spec or "").strip()
    if not clean_prompt:
        raise ValueError("Prompt or visual specification is required.")

    cache_key = hashlib.sha256(f"{job_type}:{clean_prompt}".encode("utf-8")).hexdigest()[:32]
    now = datetime.now(timezone.utc).isoformat()

    # Replay cached completed job cleanly (prevents redundant paid API calls)
    with get_db_connection() as conn:
        cached = conn.execute(
            "SELECT * FROM media_jobs WHERE user_id = ? AND cache_key = ? AND status = 'completed' ORDER BY created_at DESC LIMIT 1",
            (user.user_id, cache_key),
        ).fetchone()
        if cached:
            d = dict(cached)
            d["replayed_from_cache"] = True
            return d

    job_id = f"mjob_{uuid.uuid4().hex[:10]}"
    status = "queued"
    asset_path: Optional[str] = None
    caption = ""
    err_msg = ""

    out_dir = settings.media_dir / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)

    status = "unavailable"
    err_msg = "External media is disabled. Use the local diagrams or read-aloud controls."
    if job_type == "video_narrated":
        err_msg = "FFmpeg rendering disabled. Caption slides available."
        slides = [s.strip() for s in clean_prompt.splitlines() if s.strip()][:8]
        sb_path = out_dir / f"{job_id}_storyboard.json"
        sb_path.write_text(json.dumps({"caption_track": [
            {"start_sec": i*8, "end_sec": (i+1)*8, "text": text}
            for i, text in enumerate(slides)
        ]}, ensure_ascii=False), encoding="utf8")
        asset_path = f"/api/media/assets/{sb_path.name}"
        caption = "Caption slides available. Video rendering disabled."

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO media_jobs (job_id, user_id, conversation_id, job_type, prompt_or_spec, cache_key, status, asset_path, caption, error_message, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (job_id, user.user_id, conversation_id, job_type, clean_prompt, cache_key, status, asset_path, caption, err_msg, now, now),
        )
        conn.commit()

    return {
        "job_id": job_id,
        "job_type": job_type,
        "status": status,
        "asset_path": asset_path,
        "caption": caption,
        "error_message": err_msg,
        "replayed_from_cache": False,
    }


def list_media_jobs_for_user(user: UserProfile) -> list[dict[str, Any]]:
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM media_jobs WHERE user_id = ? ORDER BY created_at DESC LIMIT 30",
            (user.user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def cancel_media_job(user: UserProfile, job_id: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM media_jobs WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            raise FileNotFoundError("Media job not found.")
        if row["user_id"] != user.user_id and not (user.is_admin or user.role == "admin"):
            raise PermissionError("Access denied.")
        if row["status"] in ("queued", "running"):
            conn.execute("UPDATE media_jobs SET status = 'cancelled', updated_at = ? WHERE job_id = ?", (now, job_id))
            conn.commit()
            return {"job_id": job_id, "status": "cancelled"}
        return {"job_id": job_id, "status": row["status"]}
