"""Server-side Vakyam AI (Raaga v1) Text-to-Speech service with persona voice routing and LRU caching."""
from __future__ import annotations

import base64
import hashlib
import re
from collections import OrderedDict
from threading import Lock
from typing import Any

import httpx

from backend.config import settings

# Per-persona Vakyam AI voice & speaking tone profiles (verified against GET /v1/voices & avatar portraits).
PERSONA_VOICE_PROFILES: dict[str, dict[str, Any]] = {
    "jijamata": {"voice": "Vidya", "gender": "female", "speed": 0.92, "tone": "Warm, dignified and reassuring"},
    "shivaji_maharaj": {"voice": "Vikram", "gender": "male", "speed": 0.95, "tone": "Inspiring, brave and commanding"},
    "shahaji_raje": {"voice": "Mohan", "gender": "male", "speed": 0.92, "tone": "Calm, wise and stately"},
    "tanaji_malusare": {"voice": "Yash", "gender": "male", "speed": 1.03, "tone": "Bold, energetic and determined"},
    "baji_prabhu_deshpande": {"voice": "Anand", "gender": "male", "speed": 0.96, "tone": "Resolute, heroic and steady"},
    "marathi_tutor": {"voice": "Kiran", "gender": "male", "speed": 0.94, "tone": "Warm, expressive Marathi teacher"},
    "maths_guide": {"voice": "Amit", "gender": "male", "speed": 0.95, "tone": "Clear, patient and methodical"},
    "english_tutor": {"voice": "Archana", "gender": "female", "speed": 0.96, "tone": "Friendly, clear and articulate"},
    "evs1_guide": {"voice": "Kavya", "gender": "female", "speed": 1.00, "tone": "Curious, cheerful and encouraging"},
    "global_guide": {"voice": "Vikram", "gender": "male", "speed": 0.95, "tone": "Clear, helpful Standard IV guide"},
}

FEMALE_PERSONA_IDS: frozenset[str] = frozenset(
    pid for pid, p in PERSONA_VOICE_PROFILES.items() if p["gender"] == "female"
)

MALE_PERSONA_IDS: frozenset[str] = frozenset(
    pid for pid, p in PERSONA_VOICE_PROFILES.items() if p["gender"] == "male"
)

LANG_CODE_MAP: dict[str, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "mr": "mr-IN",
}

MAX_TTS_CHARS = 2800  # Vakyam AI limit is 3,000 Unicode characters
_CACHE_MAX_ENTRIES = 64
_audio_cache: OrderedDict[str, tuple[bytes, str]] = OrderedDict()
_cache_lock = Lock()


class VakyamTTSError(Exception):
    """Typed Vakyam AI error mapped to clean HTTP responses without leaking secrets."""

    def __init__(self, message: str, status_code: int = 502, code: str = "tts_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def resolve_voice_profile(persona_id: str | None = None) -> dict[str, Any]:
    """Return {voice, gender, speed, tone} for the persona; defaults strictly to male voice elsewhere."""
    clean = (persona_id or "").strip().lower()
    if clean in ("rajmata_jijamata", "jijabai"):
        clean = "jijamata"
    elif clean in ("chhatrapati_shivaji_maharaj", "shivaji"):
        clean = "shivaji_maharaj"
    elif clean in ("prakriti_guide",):
        clean = "evs1_guide"
    profile = PERSONA_VOICE_PROFILES.get(clean)
    if profile:
        return dict(profile)
    return {
        "voice": settings.vakyam_male_voice.strip() or "Vikram",
        "gender": "male",
        "speed": 0.95,
        "tone": "Clear, helpful Standard IV guide",
    }


def resolve_voice_for_persona(persona_id: str | None = None) -> tuple[str, str]:
    """Return (voice_name, voice_gender). Defaults strictly to male voice everywhere else."""
    p = resolve_voice_profile(persona_id)
    return str(p["voice"]), str(p["gender"])


def resolve_language_code(language: str | None, cleaned_text: str) -> str:
    """Resolve BCP-47 language code for Vakyam AI, auto-detecting Devanagari when lang='en'."""
    lang_key = (language or "en").strip().lower()
    if lang_key in LANG_CODE_MAP and lang_key != "en":
        return LANG_CODE_MAP[lang_key]
    devanagari = len(re.findall(r"[\u0900-\u097F]", cleaned_text))
    latin = len(re.findall(r"[A-Za-z]", cleaned_text))
    if devanagari > 0 and devanagari >= latin:
        # 'ळ' (U+0933) and common Marathi tokens distinguish Marathi from Hindi in Devanagari
        if "\u0933" in cleaned_text or re.search(
            r"(?:^|\s)(आहे|आहेत|नाही|नाहीत|होते|होता|होती|झाले|झाली|केले|केला|त्यांनी|त्यांचे|त्यांच्या|आणि|खूप|किंवा|माझे|तुमचे|आपण|पाहिजे)(?=\s|[.,!?।]|$)",
            cleaned_text,
        ):
            return "mr-IN"
        return "hi-IN"
    return LANG_CODE_MAP.get(lang_key, "en-IN")


def clean_text_for_speech(text: str) -> str:
    """Strip Markdown/citations/HTML remnants before sending text to Vakyam AI."""
    s = text or ""
    s = re.sub(r"\[EV[_ -]?\d+\]", " ", s, flags=re.I)
    s = re.sub(r"॥[^॥]{0,6}॥", "। ", s)
    s = re.sub(r"```[\s\S]*?```", " ", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"[#*_>~|]+", " ", s)
    s = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]", r" \1 ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > MAX_TTS_CHARS:
        s = s[:MAX_TTS_CHARS].rsplit(" ", 1)[0].strip()
    return s


def _cache_get(key: str) -> tuple[bytes, str] | None:
    with _cache_lock:
        val = _audio_cache.get(key)
        if val is not None:
            _audio_cache.move_to_end(key)
        return val


def _cache_put(key: str, value: tuple[bytes, str]) -> None:
    with _cache_lock:
        _audio_cache[key] = value
        _audio_cache.move_to_end(key)
        while len(_audio_cache) > _CACHE_MAX_ENTRIES:
            _audio_cache.popitem(last=False)


def _extract_error_message(resp: httpx.Response) -> str:
    try:
        data: Any = resp.json()
        if isinstance(data, dict):
            for k in ("message", "error", "detail"):
                val = data.get(k)
                if isinstance(val, str) and val.strip():
                    return val.strip()
                if isinstance(val, dict) and isinstance(val.get("message"), str):
                    return val["message"].strip()
    except Exception:
        pass
    return ""


def synthesize_speech(
    text: str,
    persona_id: str | None = None,
    language: str = "en",
) -> tuple[bytes, str, str, str, str, float, str]:
    """
    Synthesize MP3 audio strictly via Vakyam AI API.
    Returns (audio_bytes, media_type, voice_name, voice_gender, bcp47_lang, speed, tone).
    """
    api_key = settings.vakyam_api_key.strip()
    if not api_key:
        raise VakyamTTSError(
            "Vakyam AI API key is not configured on the server.",
            status_code=503,
            code="vakyam_not_configured",
        )

    cleaned = clean_text_for_speech(text)
    if not cleaned:
        raise VakyamTTSError("No readable text provided.", status_code=400, code="empty_text")

    profile = resolve_voice_profile(persona_id)
    voice = str(profile["voice"]).strip()
    voice_gender = str(profile["gender"])
    speed = float(profile["speed"])
    tone = str(profile["tone"])
    if not voice:
        raise VakyamTTSError("Vakyam AI voice name is not configured.", status_code=503, code="voice_missing")

    model_id = (settings.vakyam_model_id or "raaga-v1").strip()
    bcp47_lang = resolve_language_code(language, cleaned)
    cache_key = hashlib.sha256(f"{voice}|{model_id}|{bcp47_lang}|{speed:.2f}|{cleaned}".encode("utf-8")).hexdigest()
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached[0], cached[1], voice, voice_gender, bcp47_lang, speed, tone

    base_url = (settings.vakyam_base_url or "https://api.vakyam.ai").rstrip("/")
    url = f"{base_url}/v1/tts/generate"
    payload: dict[str, Any] = {
        "text": cleaned,
        "model_id": model_id,
        "voice": voice,
        "language": bcp47_lang,
        "output_format": "mp3",
        "sample_rate": 24000,
        "speed": speed,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        with httpx.Client(timeout=settings.vakyam_timeout) as client:
            resp = client.post(url, json=payload, headers=headers)
    except httpx.TimeoutException:
        raise VakyamTTSError(
            "Vakyam AI voice service timed out. Please try again.",
            status_code=504,
            code="vakyam_timeout",
        )
    except httpx.HTTPError:
        raise VakyamTTSError(
            "Could not reach Vakyam AI voice service. Check your connection.",
            status_code=502,
            code="vakyam_network_error",
        )

    if resp.status_code != 200:
        err_msg = _extract_error_message(resp)
        if resp.status_code == 401:
            raise VakyamTTSError(
                err_msg or "Vakyam AI authentication failed. Check VAKYAM_API_KEY.",
                status_code=401,
                code="unauthorized",
            )
        if resp.status_code == 402:
            raise VakyamTTSError(
                err_msg or "Vakyam AI plan or credits required for this request.",
                status_code=402,
                code="payment_required",
            )
        if resp.status_code == 429:
            raise VakyamTTSError(
                err_msg or "Vakyam AI rate limit reached. Please try again shortly.",
                status_code=429,
                code="rate_limited",
            )
        if resp.status_code == 404:
            raise VakyamTTSError(
                err_msg or f"Vakyam AI voice '{voice}' was not found.",
                status_code=404,
                code="voice_not_found",
            )
        raise VakyamTTSError(
            err_msg or f"Vakyam AI synthesis failed (HTTP {resp.status_code}).",
            status_code=502,
            code="vakyam_error",
        )

    try:
        body = resp.json()
    except Exception:
        raise VakyamTTSError("Vakyam AI returned an invalid response.", status_code=502, code="invalid_json")

    audio_b64 = body.get("audio") if isinstance(body, dict) else None
    if not isinstance(audio_b64, str) or not audio_b64.strip():
        raise VakyamTTSError("Vakyam AI returned empty audio.", status_code=502, code="empty_audio")

    try:
        audio_bytes = base64.b64decode(audio_b64)
    except Exception:
        raise VakyamTTSError("Vakyam AI returned corrupted audio data.", status_code=502, code="invalid_audio")

    if not audio_bytes:
        raise VakyamTTSError("Vakyam AI returned empty audio.", status_code=502, code="empty_audio")

    fmt = str(body.get("format") or "mp3").lower()
    media_type = "audio/wav" if fmt == "wav" else "audio/mpeg"
    _cache_put(cache_key, (audio_bytes, media_type))
    return audio_bytes, media_type, voice, voice_gender, bcp47_lang, speed, tone
