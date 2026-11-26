"""
LLM Provider Abstraction for VidyaVerse.

Provides a unified, provider-neutral chat completion interface supporting:
1. Local Ollama (default offline inference via qwen3:4b / local models)
2. Cloud Google Gemini (via official `google-genai` SDK)
3. Cloudflare Workers AI (Moonshot Kimi K2.7 via Cloudflare AI REST / OpenAI-compatible API)

Security:
- API keys are read server-side only from settings / environment variables.
- API keys are never logged, echoed in error messages, or returned to clients.
- Sanitizes error outputs to prevent credential leakage.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
import re
from typing import Any, Optional

import requests

from backend.config import settings

logger = logging.getLogger("vidyaverse.llm_provider")

# In-memory runtime override for instantaneous switching without requiring server restarts
_runtime_provider: Optional[str] = None


# ── Text Cleaning & Sanitization ──────────────────────────────────────────────


def _remove_thinking_tags(text: str) -> str:
    """Remove <think>…</think> internal reasoning blocks if produced by models."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _clean_output_text(text: str) -> str:
    """Strip dialog artifacts, internal reasoning blocks, and accidental labels while preserving full Markdown formatting and length."""
    clean = _remove_thinking_tags(text)

    # Cut off accidental raw reasoning scratchpad trail-offs without truncating legitimate content
    clean = re.sub(
        r"\n\n(Wait, (let me rethink|I should rethink|let me check)|Thinking Process:?|Internal Scratchpad:?).*",
        "",
        clean,
        flags=re.DOTALL | re.IGNORECASE,
    ).strip()

    # Remove accidental leading role labels e.g. 'Student:' or 'Tutor:' or 'Assistant:'
    clean = re.sub(r"^(Student|Tutor|Assistant|User):\s*", "", clean, flags=re.IGNORECASE).strip()

    # Remove accidental 'As [Persona Name],' robotic prefixes if model echoed them
    clean = re.sub(r"^As\s+[A-Z][a-zA-Z\s]{2,30},\s*", "", clean).strip()

    # Remove 'According to Passage \d+[:\s]*'
    clean = re.sub(r"According to Passage \d+[:\s]*", "", clean, flags=re.IGNORECASE).strip()

    return clean


def _sanitize_error_message(err_msg: str, api_key: str = "") -> str:
    """Sanitize error messages to ensure no secrets or API keys leak into logs or responses."""
    cleaned = str(err_msg)
    # Redact explicit key passed in
    if api_key and len(api_key.strip()) > 5:
        cleaned = cleaned.replace(api_key.strip(), "[REDACTED_API_KEY]")
    # Also redact keys configured in settings if present
    gemini_key = (settings.gemini_api_key or "").strip()
    if gemini_key and len(gemini_key) > 5:
        cleaned = cleaned.replace(gemini_key, "[REDACTED_API_KEY]")
    cf_key = (settings.cloudflare_api_key or "").strip()
    if cf_key and len(cf_key) > 5:
        cleaned = cleaned.replace(cf_key, "[REDACTED_API_KEY]")
    cf_acc = (settings.cloudflare_account_id or "").strip()
    if cf_acc and len(cf_acc) > 8:
        cleaned = cleaned.replace(cf_acc, "[REDACTED_ACCOUNT_ID]")

    # Strip standard Google AIza pattern
    cleaned = re.sub(r"AIza[0-9A-Za-z_-]{35}", "[REDACTED_API_KEY]", cleaned)
    # Strip Bearer tokens
    cleaned = re.sub(r"Bearer\s+[A-Za-z0-9_\-\.]{15,}", "Bearer [REDACTED_TOKEN]", cleaned)
    return cleaned


# ── Provider Diagnostic & Runtime Switching ───────────────────────────────────


def get_active_provider() -> str:
    """Return the normalized active provider name ('ollama', 'gemini', or 'cloudflare')."""
    global _runtime_provider
    if _runtime_provider:
        return _runtime_provider.strip().lower()
    return (settings.llm_provider or "ollama").strip().lower()


def get_active_model_name() -> str:
    """Return the model identifier currently configured for the active provider."""
    provider = get_active_provider()
    if provider == "gemini":
        return settings.gemini_model
    elif provider == "cloudflare":
        return settings.cloudflare_model
    return settings.ollama_model


def get_provider_status() -> dict[str, Any]:
    """
    Return non-sensitive status information about the active LLM provider.
    Never exposes API keys.
    """
    provider = get_active_provider()
    if provider == "gemini":
        has_key = bool(settings.gemini_api_key and settings.gemini_api_key.strip())
        return {
            "provider": "gemini",
            "model": settings.gemini_model,
            "configured": has_key,
            "has_api_key": has_key,
            "timeout_seconds": settings.gemini_timeout,
        }
    elif provider == "cloudflare":
        has_key = bool(settings.cloudflare_api_key and settings.cloudflare_api_key.strip())
        has_account = bool(settings.cloudflare_account_id and settings.cloudflare_account_id.strip())
        return {
            "provider": "cloudflare",
            "model": settings.cloudflare_model,
            "configured": has_key and (has_account or bool(settings.cloudflare_base_url)),
            "has_api_key": has_key,
            "has_account_id": has_account,
            "timeout_seconds": settings.cloudflare_timeout,
        }
    elif provider == "ollama":
        return {
            "provider": "ollama",
            "model": settings.ollama_model,
            "configured": True,
            "base_url": settings.ollama_base_url,
            "timeout_seconds": settings.ollama_timeout,
        }
    else:
        return {
            "provider": provider,
            "model": "unknown",
            "configured": False,
            "error": f"Unsupported provider '{provider}'",
        }


def get_available_providers() -> list[dict[str, Any]]:
    """Return a descriptive list of all supported providers for UI selection."""
    active = get_active_provider()
    gemini_configured = bool(settings.gemini_api_key and settings.gemini_api_key.strip())
    cf_key = bool(settings.cloudflare_api_key and settings.cloudflare_api_key.strip())
    cf_acc = bool(settings.cloudflare_account_id and settings.cloudflare_account_id.strip())
    cf_configured = cf_key and (cf_acc or bool(settings.cloudflare_base_url))

    return [
        {
            "id": "ollama",
            "name": "Local Ollama",
            "short_name": "Ollama (Local)",
            "description": "Offline local model inference on your machine",
            "model": settings.ollama_model,
            "is_active": active == "ollama",
            "is_configured": True,
            "badge": "Offline / Local",
            "icon": "laptop",
        },
        {
            "id": "gemini",
            "name": "Google Gemini",
            "short_name": "Gemini",
            "description": "Cloud LLM with Gemini 2.5 Flash",
            "model": settings.gemini_model,
            "is_active": active == "gemini",
            "is_configured": gemini_configured,
            "badge": "Google Cloud",
            "icon": "sparkles",
        },
        {
            "id": "cloudflare",
            "name": "Cloudflare Workers AI",
            "short_name": "Cloudflare AI",
            "description": f"Cloudflare Workers AI ({settings.cloudflare_model})",
            "model": settings.cloudflare_model,
            "is_active": active == "cloudflare",
            "is_configured": cf_configured,
            "badge": "Cloudflare AI",
            "icon": "cloud",
        },
    ]


def _persist_provider_to_dotenv(provider_id: str) -> None:
    """Persist LLM_PROVIDER change to project .env file without deleting or leaking existing values."""
    env_file = settings.project_root / ".env"
    if not env_file.exists():
        return

    content = env_file.read_text(encoding="utf-8")
    pattern = r"^(LLM_PROVIDER\s*=\s*).*$"
    if re.search(pattern, content, flags=re.MULTILINE):
        new_content = re.sub(pattern, f"LLM_PROVIDER={provider_id}", content, flags=re.MULTILINE)
    else:
        new_content = content + f"\nLLM_PROVIDER={provider_id}\n"

    env_file.write_text(new_content, encoding="utf-8")
    logger.info(f"Updated LLM_PROVIDER={provider_id} in .env")


def set_active_provider(provider_id: str) -> dict[str, Any]:
    """
    Switch active LLM provider dynamically at runtime.
    Persists to .env file so the selection survives server restarts.
    """
    global _runtime_provider
    normalized = (provider_id or "").strip().lower()
    if normalized not in ("ollama", "gemini", "cloudflare"):
        raise ValueError(
            f"Unsupported provider '{provider_id}'. Supported providers are: 'ollama', 'gemini', 'cloudflare'."
        )

    _runtime_provider = normalized
    settings.llm_provider = normalized

    try:
        _persist_provider_to_dotenv(normalized)
    except Exception as e:
        logger.warning(f"Could not persist provider to .env: {e}")

    return {
        "status": "success",
        "active_provider": normalized,
        "active_model": get_active_model_name(),
        "provider_status": get_provider_status(),
    }


def validate_provider_configuration() -> None:
    """
    Validate that the configured LLM provider and credentials are valid.
    Raises ValueError or RuntimeError if misconfigured.
    """
    provider = get_active_provider()
    if provider not in ("ollama", "gemini", "cloudflare"):
        raise ValueError(
            f"Invalid LLM_PROVIDER '{provider}'. Supported values are 'ollama', 'gemini', or 'cloudflare'."
        )
    if provider == "gemini":
        if not settings.gemini_api_key or not settings.gemini_api_key.strip():
            raise RuntimeError(
                "Gemini API key is not configured. Please set GEMINI_API_KEY in your .env file "
                "or switch LLM_PROVIDER=ollama."
            )
    elif provider == "cloudflare":
        if not settings.cloudflare_api_key or not settings.cloudflare_api_key.strip():
            raise RuntimeError(
                "Cloudflare API key is not configured. Please set CLOUDFLARE_API_KEY in your .env file "
                "or switch LLM_PROVIDER=ollama."
            )
        if not settings.cloudflare_account_id and not settings.cloudflare_base_url:
            raise RuntimeError(
                "Cloudflare Account ID is not configured. Please set CLOUDFLARE_ACCOUNT_ID in your .env file."
            )


# ── Ollama Provider Adapter ───────────────────────────────────────────────────


def generate_with_ollama(
    messages: list[dict],
    temperature: float = 0.25,
    max_tokens: int = 2048,
) -> str:
    """
    Send structured chat messages to Ollama's /api/chat endpoint.
    Maintains local fallback across available local models.
    """
    url = f"{settings.ollama_base_url}/api/chat"
    models_to_try = [settings.ollama_model]
    if "qwen3:4b" not in models_to_try:
        models_to_try.append("qwen3:4b")
    if "qwen3:0.6b" not in models_to_try:
        models_to_try.append("qwen3:0.6b")

    prefix_anchor = ""
    effective_messages = list(messages)
    if effective_messages and effective_messages[-1].get("role") == "assistant":
        prefix_anchor = effective_messages[-1].get("content", "")

    last_error = None
    for model_name in models_to_try:
        payload = {
            "model": model_name,
            "messages": effective_messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_thread": 6,
                "num_ctx": 2048,
                "stop": [
                    "<|im_end|>",
                    "<|im_start|>",
                ],
            },
        }

        try:
            resp = requests.post(url, json=payload, timeout=settings.ollama_timeout)
            if resp.status_code == 404 and model_name != models_to_try[-1]:
                continue
            resp.raise_for_status()
            data = resp.json()
            msg = data.get("message", {})
            raw = msg.get("content", "").strip()
            # Fallback for reasoning models where answer was placed in thinking block
            if not raw and msg.get("thinking"):
                raw = msg.get("thinking", "").strip()
            if prefix_anchor and raw:
                raw = prefix_anchor + raw
            elif prefix_anchor and not raw:
                raw = prefix_anchor
            if raw:
                return _clean_output_text(raw)
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {settings.ollama_base_url}. "
                "Make sure Ollama is running: `ollama serve`"
            )
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Ollama timed out after {settings.ollama_timeout}s. "
                "The model may be loading. Try again in a moment."
            )
        except requests.exceptions.HTTPError as e:
            if resp.status_code == 404 and model_name != models_to_try[-1]:
                continue
            raise RuntimeError(f"Ollama HTTP error: {e}")
        except Exception as e:
            last_error = e

    if last_error:
        raise RuntimeError(f"Ollama error: {last_error}")
    raise RuntimeError("Ollama failed to generate response")


# ── Google Gemini Provider Adapter ────────────────────────────────────────────


def generate_with_gemini(
    messages: list[dict],
    temperature: float = 0.25,
    max_tokens: int = 2048,
) -> str:
    """
    Send chat messages to Google Gemini API using the official `google-genai` SDK.
    Preserves system instructions, conversation history, and handles prefix anchors.
    """
    api_key = (settings.gemini_api_key or "").strip()
    if not api_key:
        raise RuntimeError(
            "Gemini API key is not configured. Please set GEMINI_API_KEY in your .env file "
            "or switch LLM_PROVIDER=ollama."
        )

    try:
        from google import genai
        from google.genai import types, errors
    except ImportError as e:
        raise RuntimeError(
            f"google-genai package is not installed: {e}. Run `pip install google-genai`."
        )

    # Separate system instruction from dialogue turns
    system_parts: list[str] = []
    dialogue_messages: list[dict] = []

    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "system":
            if content:
                system_parts.append(content)
        else:
            dialogue_messages.append({"role": role, "content": content})

    system_instruction = "\n\n".join(system_parts) if system_parts else None

    # Handle trailing assistant message as prefix anchor
    prefix_anchor = ""
    if dialogue_messages and dialogue_messages[-1].get("role") == "assistant":
        prefix_anchor = dialogue_messages[-1].get("content", "")
        dialogue_messages = dialogue_messages[:-1]

    # Convert dialogue to Gemini types.Content
    # Gemini uses 'user' and 'model' roles
    contents: list[types.Content] = []
    for msg in dialogue_messages:
        role = "model" if msg.get("role") == "assistant" else "user"
        content = msg.get("content", "")
        if content:
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=content)],
                )
            )

    # Ensure at least one user content exists
    if not contents:
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text="Please proceed.")],
            )
        )

    # Gemini generation configuration - generous token limit and no premature stop sequences
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=max_tokens,
    )

    try:
        client = genai.Client(
            api_key=api_key,
            http_options={"timeout": settings.gemini_timeout * 1000},
        )
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=config,
        )
        raw_text = response.text or ""
        if prefix_anchor and raw_text:
            raw_text = prefix_anchor + raw_text
        elif prefix_anchor and not raw_text:
            raw_text = prefix_anchor
        return _clean_output_text(raw_text)

    except errors.APIError as e:
        safe_msg = _sanitize_error_message(str(e), api_key)
        code = getattr(e, "code", None)
        if code in (401, 403) or "unauthenticated" in safe_msg.lower() or "api_key" in safe_msg.lower():
            raise RuntimeError(
                f"Gemini API authentication failed: {safe_msg}. Verify your GEMINI_API_KEY."
            )
        elif code == 404 or "not found" in safe_msg.lower():
            raise RuntimeError(
                f"Configured Gemini model '{settings.gemini_model}' was not found or is unsupported."
            )
        elif code == 429 or "resource_exhausted" in safe_msg.lower():
            raise RuntimeError(
                f"Gemini API rate limit exceeded: {safe_msg}. Please wait a moment and try again."
            )
        raise RuntimeError(f"Gemini API error: {safe_msg}")

    except Exception as e:
        safe_msg = _sanitize_error_message(str(e), api_key)
        raise RuntimeError(f"Gemini generation error: {safe_msg}")


# ── Cloudflare Workers AI Adapter (Moonshot Kimi K2.7) ────────────────────────


def generate_with_cloudflare(
    messages: list[dict],
    temperature: float = 0.25,
    max_tokens: int = 2048,
) -> str:
    """
    Send chat messages to Cloudflare Workers AI / AI Gateway for Moonshot Kimi K2.7.
    Supports both OpenAI-compatible `/v1/chat/completions` and `/ai/run/{model}` endpoints.
    Preserves system instructions, conversation history, and handles prefix anchors.
    """
    api_key = (settings.cloudflare_api_key or "").strip()
    if not api_key:
        raise RuntimeError(
            "Cloudflare API key is not configured. Please set CLOUDFLARE_API_KEY in your .env file "
            "or select another provider."
        )

    account_id = (settings.cloudflare_account_id or "").strip()
    base_url = (settings.cloudflare_base_url or "").strip()

    # Ignore generic website URLs like https://cloudflare.com
    if base_url and ("cloudflare.com" in base_url and "api.cloudflare.com" not in base_url and "gateway.ai.cloudflare.com" not in base_url):
        base_url = ""

    if not account_id and not base_url:
        raise RuntimeError(
            "Cloudflare Account ID is not configured. Please set CLOUDFLARE_ACCOUNT_ID in your .env file."
        )

    # Prefix anchor handling
    prefix_anchor = ""
    effective_messages = list(messages)
    if effective_messages and effective_messages[-1].get("role") == "assistant":
        prefix_anchor = effective_messages[-1].get("content", "")

    # Headers for Cloudflare Workers AI
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    # Determine endpoint URL
    if base_url:
        if base_url.endswith("/chat/completions"):
            url = base_url
        elif "/run/" in base_url:
            url = base_url
        elif "/v1" in base_url or "/workers-ai" in base_url:
            url = f"{base_url.rstrip('/')}/chat/completions"
        else:
            url = f"{base_url.rstrip('/')}/ai/v1/chat/completions"
    else:
        # Standard Cloudflare Workers AI OpenAI-compatible endpoint
        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions"

    requested_model = settings.cloudflare_model or "@cf/meta/llama-3.3-70b-instruct-fp8-fast"

    # List of models to try if the requested model is deprecated (e.g. Moonshot Kimi deprecated on 2026-11-20)
    models_to_try = [requested_model]
    if "@cf/meta/llama-3.3-70b-instruct-fp8-fast" not in models_to_try:
        models_to_try.append("@cf/meta/llama-3.3-70b-instruct-fp8-fast")

    last_error = None
    for model_name in models_to_try:
        payload = {
            "model": model_name,
            "messages": effective_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=settings.cloudflare_timeout)

            # If the model is deprecated (410) or not found (400/404) and we have a fallback
            if resp.status_code in (400, 404, 410) and model_name != models_to_try[-1]:
                logger.warning(
                    f"Cloudflare model '{model_name}' returned status {resp.status_code}. "
                    f"Falling back to '{models_to_try[-1]}'."
                )
                continue

            # If the OpenAI-compatible v1 endpoint returns 404 and we used default url, try direct /ai/run/{model}
            if resp.status_code == 404 and not base_url:
                direct_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_name}"
                direct_payload = {
                    "messages": effective_messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                resp = requests.post(
                    direct_url,
                    headers=headers,
                    json=direct_payload,
                    timeout=settings.cloudflare_timeout,
                )

            resp.raise_for_status()
            data = resp.json()

            raw_text = ""
            # 1. Check OpenAI-style choices
            if "choices" in data and len(data["choices"]) > 0:
                raw_text = data["choices"][0].get("message", {}).get("content", "")
            # 2. Check native Cloudflare Workers AI result object
            elif "result" in data:
                result_obj = data["result"]
                if isinstance(result_obj, dict):
                    raw_text = result_obj.get("response", "") or result_obj.get("content", "")
                elif isinstance(result_obj, str):
                    raw_text = result_obj
            # 3. Direct response field
            elif "response" in data:
                raw_text = data["response"]

            if prefix_anchor and raw_text:
                raw_text = prefix_anchor + raw_text
            elif prefix_anchor and not raw_text:
                raw_text = prefix_anchor

            return _clean_output_text(raw_text)

        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Cloudflare Workers AI timed out after {settings.cloudflare_timeout}s. "
                "Please try again in a moment."
            )
        except requests.exceptions.ConnectionError as e:
            safe_msg = _sanitize_error_message(str(e), api_key)
            raise RuntimeError(f"Cannot connect to Cloudflare Workers AI: {safe_msg}")
        except requests.exceptions.HTTPError as e:
            safe_msg = _sanitize_error_message(str(e), api_key)
            status_code = getattr(resp, "status_code", None)
            if status_code in (401, 403):
                raise RuntimeError(
                    f"Cloudflare API authentication failed. Verify your CLOUDFLARE_API_KEY and CLOUDFLARE_ACCOUNT_ID."
                )
            elif status_code == 410:
                raise RuntimeError(
                    f"Cloudflare model '{model_name}' has been deprecated by Cloudflare. "
                    "Please set CLOUDFLARE_MODEL=@cf/meta/llama-3.3-70b-instruct-fp8-fast in .env."
                )
            elif status_code == 404:
                raise RuntimeError(
                    f"Cloudflare model '{model_name}' or endpoint not found."
                )
            elif status_code == 429:
                raise RuntimeError(
                    f"Cloudflare Workers AI rate limit exceeded. Please wait a moment and try again."
                )
            raise RuntimeError(f"Cloudflare API error: {safe_msg}")
        except Exception as e:
            last_error = e

    if last_error:
        safe_msg = _sanitize_error_message(str(last_error), api_key)
        raise RuntimeError(f"Cloudflare generation error: {safe_msg}")
    raise RuntimeError("Cloudflare failed to generate response")


# ── Unified Generation Interface ──────────────────────────────────────────────


def generate_chat_completion(
    messages: list[dict],
    temperature: float = 0.25,
    max_tokens: int = 2048,
) -> str:
    """
    Unified entry point for chat completion.
    Delegates to the configured LLM provider (Ollama, Gemini, or Cloudflare).
    """
    provider = get_active_provider()
    if provider == "ollama":
        return generate_with_ollama(messages, temperature=temperature, max_tokens=max_tokens)
    elif provider == "gemini":
        return generate_with_gemini(messages, temperature=temperature, max_tokens=max_tokens)
    elif provider == "cloudflare":
        return generate_with_cloudflare(messages, temperature=temperature, max_tokens=max_tokens)
    else:
        raise ValueError(
            f"Invalid LLM_PROVIDER '{provider}'. Supported providers are: 'ollama', 'gemini', 'cloudflare'."
        )


