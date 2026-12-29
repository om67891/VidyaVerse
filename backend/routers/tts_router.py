"""Vakyam AI Text-to-Speech API router (strictly Vakyam AI, no ElevenLabs or browser fallback)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.config import settings
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import require_user
from backend.services.vakyam_tts import (
    FEMALE_PERSONA_IDS,
    PERSONA_VOICE_PROFILES,
    VakyamTTSError,
    resolve_voice_profile,
    synthesize_speech,
)

router = APIRouter(prefix="/api/tts", tags=["Text-to-Speech"])


class TTSSpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=6000)
    persona_id: str | None = None
    language: str = Field(default="en", pattern="^(en|hi|mr)$")


@router.get("/status")
def tts_status(user: UserProfile = Depends(require_user)) -> dict:
    """Return non-secret Vakyam AI TTS configuration status."""
    return {
        "provider": "vakyam",
        "configured": bool(settings.vakyam_api_key.strip()),
        "model_id": settings.vakyam_model_id,
        "male_voice": settings.vakyam_male_voice,
        "female_voice": settings.vakyam_female_voice,
        "female_persona_ids": sorted(FEMALE_PERSONA_IDS),
        "persona_profiles": PERSONA_VOICE_PROFILES,
    }


@router.post("/speak")
def tts_speak(payload: TTSSpeakRequest, user: UserProfile = Depends(require_user)) -> Response:
    try:
        audio_bytes, media_type, voice_name, voice_gender, bcp47_lang, speed, tone = synthesize_speech(
            text=payload.text,
            persona_id=payload.persona_id,
            language=payload.language,
        )
    except VakyamTTSError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )

    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers={
            "X-TTS-Provider": "vakyam",
            "X-TTS-Voice": voice_name,
            "X-TTS-Voice-Gender": voice_gender,
            "X-TTS-Language": bcp47_lang,
            "X-TTS-Speed": f"{speed:.2f}",
            "X-TTS-Tone": tone,
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.get("/voice-for-persona")
def tts_voice_for_persona(persona_id: str | None = None, user: UserProfile = Depends(require_user)) -> dict:
    profile = resolve_voice_profile(persona_id)
    return {
        "persona_id": persona_id,
        "voice": profile["voice"],
        "voice_gender": profile["gender"],
        "speed": profile["speed"],
        "tone": profile["tone"],
        "provider": "vakyam",
    }
