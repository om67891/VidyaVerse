"""Compatibility facade for the Groq-only gateway."""
from __future__ import annotations

import logging
import re
from typing import Any

from backend.config import settings
from backend.core.security import sanitize_log_text
from backend.services.models.gateway import get_model_gateway, strip_reasoning_artifacts

logger = logging.getLogger(__name__)


def _sanitize_error_message(err_msg: str, api_key: str = "") -> str:
    s = sanitize_log_text(err_msg or "")
    if api_key and api_key.strip():
        s = s.replace(api_key.strip(), "[REDACTED_SECRET]")
    return s


def _remove_thinking_tags(text: str) -> str:
    return strip_reasoning_artifacts(text)


def _clean_output_text(text: str) -> str:
    cleaned = strip_reasoning_artifacts(text)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def get_active_provider() -> str:
    return "groq"


def get_active_model_name() -> str:
    return settings.groq_model.strip()


def get_provider_status() -> dict[str, Any]:
    gw = get_model_gateway()
    return dict(provider="groq", model=get_active_model_name(), configured=gw.configured(),
                model_available=gw.available if gw.configured() else False)


def validate_provider_configuration() -> None:
    if not get_model_gateway().configured():
        raise ValueError("Groq is unavailable.")


def get_available_providers() -> list[dict[str, Any]]:
    return [dict(id="groq", name="Groq", is_active=True, is_configured=get_model_gateway().configured(),
                 model=get_active_model_name())]


def set_active_provider(provider_id: str) -> dict[str, Any]:
    if provider_id != "groq":
        raise ValueError("Only Groq is enabled.")
    return get_provider_status()


def generate_chat_completion(messages: list[dict], temperature: float = 0.25, max_tokens: int = 2048) -> str:
    return get_model_gateway().generate(messages, provider=get_active_provider(), temperature=temperature, max_tokens=max_tokens).content
