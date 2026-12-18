"""Groq text gateway. Legacy transports are disabled."""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Iterator, Optional

import httpx
from pydantic import BaseModel

from backend.config import settings
from backend.core.security import sanitize_log_text
from backend.database.connection import get_db_connection

_THINK_TAG_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class ModelGatewayError(RuntimeError):
    def __init__(self, code: str, message: str, provider: str = ""):
        super().__init__(message)
        self.code = code
        self.provider = provider


class NormalizedModelResponse(BaseModel):
    content: str
    provider: str
    model_id: str
    finish_reason: str = "stop"
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    tool_calls: list[dict[str, Any]] = []
    structured_payload: Optional[dict[str, Any]] = None


def strip_reasoning_artifacts(text: str) -> str:
    """Strictly remove <think> blocks or internal chain-of-thought prefixes; never leak reasoning."""
    cleaned = _THINK_TAG_RE.sub("", text or "")
    cleaned = re.sub(r"^\s*(?:Thinking Process|Reasoning|Internal Thought)\s*:\s*.*?(?:\n\n|$)", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    # Strip occasional un-tagged meta-reasoning intro paragraph emitted by small local models
    cleaned = re.sub(
        r"^\s*(?:Hmm,\s*the user|Okay,\s*the user is asking|Let me think|I need to check|We are given (?:a|the) student question)[^\n]*(?:\n\n|\n(?=[A-Z\u0900-\u097F\*]))",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"<(?:think|reasoning|analysis)\b[^>]*>.*?(?:</(?:think|reasoning|analysis)>|$)", "", cleaned, flags=re.I | re.S)
    if re.search(r"(?im)^\s*(?:system|assistant|student|tutor|developer|tool|policy|internal reasoning)\s*:|</(?:think|analysis|reasoning)>|<\|", cleaned):
        return ""
    return cleaned.strip()


class _CircuitBreaker:
    def __init__(self, threshold: int = 4, cooldown_sec: float = 45.0):
        self.threshold = threshold
        self.cooldown_sec = cooldown_sec
        self._lock = threading.Lock()
        self._failures: dict[str, int] = {}
        self._opened_at: dict[str, float] = {}

    def assert_closed(self, provider: str) -> None:
        with self._lock:
            opened = self._opened_at.get(provider)
            if opened is not None:
                if time.monotonic() - opened < self.cooldown_sec:
                    raise ModelGatewayError(
                        "CIRCUIT_OPEN",
                        f"Provider '{provider}' temporarily paused after repeated errors. Please try again shortly.",
                        provider=provider,
                    )
                self._opened_at.pop(provider, None)
                self._failures[provider] = 0

    def record_success(self, provider: str) -> None:
        with self._lock:
            self._failures[provider] = 0
            self._opened_at.pop(provider, None)

    def record_failure(self, provider: str) -> None:
        with self._lock:
            cnt = self._failures.get(provider, 0) + 1
            self._failures[provider] = cnt
            if cnt >= self.threshold:
                self._opened_at[provider] = time.monotonic()


class ModelGateway:
    def __init__(self) -> None:
        self._sem = threading.Semaphore(max(1, settings.max_concurrent_inferences))
        self._cb = _CircuitBreaker()
        self.available: Optional[bool] = None
        self.limits = {}

    def configured(self) -> bool:
        return bool(settings.groq_api_key.strip() and settings.groq_model.strip() and not settings.offline_strict_mode)

    def resolve_provider_and_model(
        self,
        preferred_provider: Optional[str] = None,
        tier: str = "standard",
    ) -> tuple[str, str]:
        if preferred_provider and preferred_provider != "groq":
            raise ModelGatewayError("PROVIDER_DISABLED", "Only Groq is enabled.")
        return "groq", settings.groq_model.strip()

    def _log_usage(
        self,
        user_id: Optional[str],
        role: Optional[str],
        provider: str,
        model_id: str,
        tokens_in: int,
        tokens_out: int,
        latency_ms: int,
        status: str,
    ) -> None:
        try:
            with get_db_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO provider_usage_logs (user_id, role, provider, model_id, tokens_in, tokens_out, latency_ms, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (user_id, role, provider, model_id, tokens_in, tokens_out, latency_ms, status, datetime.now(timezone.utc).isoformat()),
                )
                conn.commit()
        except Exception:
            pass

    def _check_daily_budget(self, provider: str, is_demo_manual: bool = False) -> None:
        limit = settings.groq_daily_token_budget
        reserve_pct = max(0., min(90., settings.groq_demo_reserve_pct))
        effective_limit = limit if is_demo_manual else int(limit * (1.0 - reserve_pct / 100.0))
        day_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        try:
            with get_db_connection() as conn:
                used = conn.execute(
                    "SELECT COALESCE(SUM(tokens_in + tokens_out), 0) FROM provider_usage_logs WHERE provider = ? AND created_at LIKE ?",
                    (provider, f"{day_prefix}%"),
                ).fetchone()[0]
                if used >= limit:
                    raise ModelGatewayError("QUOTA_EXHAUSTED", f"Daily {provider.title()} token budget reached ({used}/{limit} tokens).", provider=provider)
                if used >= effective_limit:
                    raise ModelGatewayError(
                        "DEMO_QUOTA_RESERVED",
                        f"Automated {provider.title()} usage paused to preserve {reserve_pct:.0f}% manual demo quota reserve.",
                        provider=provider,
                    )
        except ModelGatewayError:
            raise
        except Exception:
            pass

    def get_usage_summary(self) -> dict[str, Any]:
        day_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        limit = settings.groq_daily_token_budget
        reserve_pct = max(0.0, min(90.0, float(settings.groq_demo_reserve_pct)))
        auto_limit = int(limit * (1.0 - reserve_pct / 100.0))
        with get_db_connection() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS reqs,
                       COALESCE(SUM(tokens_in), 0) AS tin,
                       COALESCE(SUM(tokens_out), 0) AS tout
                FROM provider_usage_logs
                WHERE provider = 'groq' AND created_at LIKE ?
                """,
                (f"{day_prefix}%",),
            ).fetchone()
        used = int(row["tin"] or 0) + int(row["tout"] or 0)
        return {
            "rate_limits": self.limits,
            "provider": "groq",
            "model_id": settings.groq_model,
            "configured": self.configured(),
            "date_utc": day_prefix,
            "requests_today": int(row["reqs"] or 0),
            "tokens_in_today": int(row["tin"] or 0),
            "tokens_out_today": int(row["tout"] or 0),
            "total_tokens_today": used,
            "daily_token_budget": limit,
            "demo_reserve_pct": reserve_pct,
            "automated_token_ceiling": auto_limit,
            "remaining_automated_tokens": max(0, auto_limit - used),
            "remaining_total_tokens": max(0, limit - used),
        }

    def generate(
        self,
        messages: list[dict[str, Any]],
        provider: Optional[str] = None,
        tier: str = "standard",
        temperature: float = 0.25,
        max_tokens: Optional[int] = None,
        user_id: Optional[str] = None,
        role: Optional[str] = None,
        is_demo_manual: bool = False,
        output_schema: Optional[dict[str, Any]] = None,
    ) -> NormalizedModelResponse:
        active_prov, model_id = self.resolve_provider_and_model(provider, tier=tier)
        if not self.configured():
            raise ModelGatewayError("GROQ_NOT_CONFIGURED", "Groq tutoring is unavailable. The server needs a key and model with online access enabled.", "groq")

        self._cb.assert_closed(active_prov)
        self._check_daily_budget(active_prov, is_demo_manual=is_demo_manual)
        budget_out = min(max_tokens or settings.llm_max_output_tokens, settings.llm_max_output_tokens)

        acquired = self._sem.acquire(timeout=30)
        if not acquired:
            raise ModelGatewayError("QUEUE_BUSY", "Tutor queue is busy. Please retry in a few seconds.", provider=active_prov)

        t0 = time.monotonic()
        try:
            resp = self._call_groq(messages, model_id, temperature, budget_out, output_schema)
            self.available = True
            resp.latency_ms = int((time.monotonic() - t0) * 1000)
            self._cb.record_success(active_prov)
            self._log_usage(user_id, role, active_prov, resp.model_id, resp.tokens_in, resp.tokens_out, resp.latency_ms, "ok")
            return resp
        except ModelGatewayError as exc:
            self.available = False
            if exc.code not in ("AUTH_INVALID", "MODEL_UNAVAILABLE", "QUOTA_EXHAUSTED"):
                self._cb.record_failure(active_prov)
            self._log_usage(user_id, role, active_prov, model_id, 0, 0, int((time.monotonic() - t0) * 1000), exc.code)
            raise
        except Exception as exc:
            self._cb.record_failure(active_prov)
            self.available = False
            safe_msg = "Groq request failed."
            self._log_usage(user_id, role, active_prov, model_id, 0, 0, int((time.monotonic() - t0) * 1000), "error")
            raise ModelGatewayError("PROVIDER_ERROR", safe_msg, provider=active_prov) from exc
        finally:
            self._sem.release()

    def _call_groq(self, messages, model_id, temperature, max_tokens, output_schema=None) -> NormalizedModelResponse:
        base = settings.groq_base_url.rstrip("/")
        if base != "https://api.groq.com/openai/v1":
            raise ModelGatewayError("INVALID_ENDPOINT", "Check the Groq base URL.", "groq")
        payload = dict(messages=messages, model=model_id, temperature=temperature, max_tokens=max_tokens, stream=False)
        if model_id.startswith("openai/gpt-oss-"):
            payload["reasoning_effort"] = "low"
            payload["max_completion_tokens"] = min(settings.llm_max_output_tokens,payload.pop("max_tokens")+500)
            payload["response_format"] = {"type":"json_schema","json_schema":{
                "name":"lesson","strict":True,"schema":{"type":"object","properties":{"answer":{"type":"string"}},
                "required":["answer"],"additionalProperties":False}}}
            if output_schema:
                payload["response_format"]["json_schema"].update(name="question", schema=output_schema)
        headers = {"Authorization": "Bearer " + settings.groq_api_key.strip()}
        with httpx.Client(timeout=settings.groq_timeout) as client:
            for attempt in range(2):
                try:
                    response = client.post(base + "/chat/completions", json=payload, headers=headers)
                except httpx.TimeoutException as exc:
                    raise ModelGatewayError("TIMEOUT", "Groq timed out. Please retry.", "groq") from exc
                if response.status_code == 400 and not attempt and "response_format" in payload:
                    try:
                        failure = response.json()["error"]["code"]
                    except (ValueError, TypeError, KeyError):
                        failure = None
                    if failure == "json_validate_failed":
                        payload["temperature"] = 0.0
                        payload["messages"] = [*messages,{"role":"user","content":
                            "Use the required JSON schema. Keep the answer concise. Use plain Unicode without LaTeX or backslashes."}]
                        continue
                if response.status_code not in (502, 503, 504) or attempt:
                    break
                time.sleep(0.3)
        self.limits = {k:v for k,v in getattr(response,"headers",{}).items()
                       if k.startswith("x-ratelimit-") or k=="retry-after"}
        code = response.status_code
        if code in (401, 403):
            raise ModelGatewayError("AUTH_INVALID", "Groq rejected server credentials.", "groq")
        if code == 429:
            raise ModelGatewayError("QUOTA_EXHAUSTED", "Groq rate or quota limit reached. Retry later.", "groq")
        if code in (404, 410) or (code == 400 and "model" in response.text.lower()):
            raise ModelGatewayError("MODEL_UNAVAILABLE", "The selected Groq model is unavailable.", "groq")
        if code != 200:
            raise ModelGatewayError("UPSTREAM_ERROR", f"Groq returned HTTP {code}.", "groq")
        try:
            data = response.json()
            choice = data["choices"][0]
            content = strip_reasoning_artifacts(choice["message"]["content"])
            if "response_format" in payload and not output_schema:
                content = strip_reasoning_artifacts(json.loads(content)["answer"])
            usage = data.get("usage") or {}
            if not content or choice.get("finish_reason") != "stop" or settings.groq_api_key.strip() in content:
                raise ValueError
            return NormalizedModelResponse(content=content, provider="groq", model_id=data.get("model") or model_id,
                finish_reason=choice["finish_reason"], tokens_in=int(usage.get("prompt_tokens", 0)),
                tokens_out=int(usage.get("completion_tokens", 0)))
        except (IndexError, KeyError, ValueError, TypeError, AttributeError) as exc:
            raise ModelGatewayError("MALFORMED_OUTPUT", "Groq returned an incomplete response. Please retry.", "groq") from exc

    def _call_kimi(self, messages: list[dict[str, Any]], model_id: str, temperature: float, max_tokens: int) -> NormalizedModelResponse:
        key = settings.effective_kimi_api_key
        if not key:
            raise ModelGatewayError(
                "KIMI_NOT_CONFIGURED",
                "Moonshot AI Kimi key (MOONSHOT_API_KEY / KIMI_API_KEY) is not configured on this server.",
                provider="kimi",
            )
        base = settings.kimi_base_url.rstrip("/")
        url = f"{base}/chat/completions" if "/chat/completions" not in base else base
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        last_err: Optional[Exception] = None
        for attempt in range(2):
            try:
                with httpx.Client(timeout=settings.kimi_timeout) as client:
                    r = client.post(url, headers=headers, json=payload)
                if r.status_code in (429, 502, 503, 504) and attempt == 0:
                    time.sleep(1.2)
                    continue
                if r.status_code in (401, 403):
                    raise ModelGatewayError("AUTH_INVALID", "Configured Moonshot Kimi API key was rejected.", provider="kimi")
                if r.status_code == 429:
                    raise ModelGatewayError("QUOTA_EXHAUSTED", "Moonshot AI Kimi API rate limit or quota reached; please wait before retrying.", provider="kimi")
                if r.status_code >= 400:
                    raise ModelGatewayError("UPSTREAM_ERROR", sanitize_log_text(f"Kimi HTTP {r.status_code}: {r.text[:200]}"), provider="kimi")
                data = r.json()
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                raw_text = strip_reasoning_artifacts(msg.get("content") or "")
                if not raw_text and not msg.get("tool_calls"):
                    raise ModelGatewayError("EMPTY_OUTPUT", "Kimi returned an empty response.", provider="kimi")
                usage = data.get("usage") or {}
                return NormalizedModelResponse(
                    content=raw_text,
                    provider="kimi",
                    model_id=data.get("model") or model_id,
                    finish_reason=str(choice.get("finish_reason") or "stop"),
                    tokens_in=int(usage.get("prompt_tokens") or 0),
                    tokens_out=int(usage.get("completion_tokens") or 0),
                    tool_calls=msg.get("tool_calls") or [],
                )
            except ModelGatewayError:
                raise
            except httpx.TimeoutException as exc:
                last_err = exc
                if attempt == 0:
                    continue
                raise ModelGatewayError("TIMEOUT", "Kimi request timed out.", provider="kimi") from exc
            except Exception as exc:
                last_err = exc
                break
        raise ModelGatewayError("UPSTREAM_ERROR", sanitize_log_text(str(last_err or "Kimi call failed")), provider="kimi")

    def _call_grok(self, messages: list[dict[str, Any]], model_id: str, temperature: float, max_tokens: int) -> NormalizedModelResponse:
        key = settings.effective_grok_api_key
        if not key:
            raise ModelGatewayError(
                "GROK_NOT_CONFIGURED",
                "Grok API key (XAI_API_KEY) is not configured on this server.",
                provider="grok",
            )
        base = settings.grok_base_url.rstrip("/")
        url = f"{base}/chat/completions"
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        last_err: Optional[Exception] = None
        for attempt in range(2):
            try:
                with httpx.Client(timeout=settings.grok_timeout) as client:
                    r = client.post(url, headers=headers, json=payload)
                if r.status_code in (429, 502, 503, 504) and attempt == 0:
                    time.sleep(1.2)
                    continue
                if r.status_code in (401, 403):
                    raise ModelGatewayError("AUTH_INVALID", "Configured Grok API key was rejected.", provider="grok")
                if r.status_code >= 400:
                    raise ModelGatewayError("UPSTREAM_ERROR", sanitize_log_text(f"Grok HTTP {r.status_code}: {r.text[:200]}"), provider="grok")
                data = r.json()
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                raw_text = strip_reasoning_artifacts(msg.get("content") or "")
                if not raw_text and not msg.get("tool_calls"):
                    raise ModelGatewayError("EMPTY_OUTPUT", "Grok returned an empty response.", provider="grok")
                usage = data.get("usage") or {}
                return NormalizedModelResponse(
                    content=raw_text,
                    provider="grok",
                    model_id=data.get("model") or model_id,
                    finish_reason=str(choice.get("finish_reason") or "stop"),
                    tokens_in=int(usage.get("prompt_tokens") or 0),
                    tokens_out=int(usage.get("completion_tokens") or 0),
                    tool_calls=msg.get("tool_calls") or [],
                )
            except ModelGatewayError:
                raise
            except httpx.TimeoutException as exc:
                last_err = exc
                if attempt == 0:
                    continue
                raise ModelGatewayError("TIMEOUT", "Grok request timed out.", provider="grok") from exc
            except Exception as exc:
                last_err = exc
                break
        raise ModelGatewayError("UPSTREAM_ERROR", sanitize_log_text(str(last_err or "Grok call failed")), provider="grok")

    def _cloudflare_openai_base(self, acc: str) -> str:
        raw = (settings.cloudflare_base_url or "").strip().rstrip("/")
        # Never hit cloudflare.com marketing domain; use documented OpenAI-compatible api.cloudflare.com endpoint cleanly
        if not raw or raw in ("https://cloudflare.com", "http://cloudflare.com", "https://api.cloudflare.com"):
            return f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/v1"
        if "/ai/v1" in raw:
            return raw.split("/chat/completions")[0].rstrip("/")
        if f"/accounts/{acc}" in raw:
            return f"{raw}/ai/v1"
        return f"{raw}/client/v4/accounts/{acc}/ai/v1"

    def _call_cloudflare(self, messages: list[dict[str, Any]], model_id: str, temperature: float, max_tokens: int) -> NormalizedModelResponse:
        key = (settings.cloudflare_api_key or "").strip()
        acc = (settings.cloudflare_account_id or "").strip()
        if not key or not acc:
            raise ModelGatewayError("CF_NOT_CONFIGURED", "Cloudflare Workers AI credentials missing.", provider="cloudflare")
        api_base = self._cloudflare_openai_base(acc)
        url = f"{api_base}/chat/completions"
        payload = {"model": model_id, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        with httpx.Client(timeout=settings.cloudflare_timeout) as client:
            r = client.post(url, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, json=payload)
        if r.status_code >= 400:
            if "kimi" in model_id.lower() and r.status_code in (400, 404, 410):
                raise ModelGatewayError(
                    "MODEL_DEPRECATED",
                    f"Cloudflare model '{model_id}' is deprecated/unavailable in your Workers AI catalog. Configure LLM_PROVIDER=kimi with MOONSHOT_API_KEY or select an active model.",
                    provider="cloudflare",
                )
            raise ModelGatewayError("UPSTREAM_ERROR", sanitize_log_text(f"Cloudflare HTTP {r.status_code}: {r.text[:200]}"), provider="cloudflare")
        data = r.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = strip_reasoning_artifacts(msg.get("content") or "")
        if not content:
            raise ModelGatewayError("EMPTY_OUTPUT", "Cloudflare returned an empty response.", provider="cloudflare")
        usage = data.get("usage") or {}
        return NormalizedModelResponse(
            content=content,
            provider="cloudflare",
            model_id=data.get("model") or model_id,
            finish_reason=str(choice.get("finish_reason") or "stop"),
            tokens_in=int(usage.get("prompt_tokens") or 0),
            tokens_out=int(usage.get("completion_tokens") or 0),
        )

    def _call_gemini(self, messages: list[dict[str, Any]], model_id: str, temperature: float, max_tokens: int) -> NormalizedModelResponse:
        key = (settings.gemini_api_key or "").strip()
        if not key:
            raise ModelGatewayError("GEMINI_NOT_CONFIGURED", "GEMINI_API_KEY is not configured.", provider="gemini")
        from google import genai
        from google.genai import types

        sys_parts = [m["content"] for m in messages if m.get("role") == "system"]
        convo = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages if m.get("role") != "system")
        client = genai.Client(api_key=key)
        res = client.models.generate_content(
            model=model_id,
            contents=convo,
            config=types.GenerateContentConfig(
                system_instruction="\n".join(sys_parts) if sys_parts else None,
                temperature=temperature,
                max_output_tokens=max_tokens,
            ),
        )
        txt = strip_reasoning_artifacts(getattr(res, "text", "") or "")
        if not txt:
            raise ModelGatewayError("EMPTY_OUTPUT", "Gemini returned an empty response.", provider="gemini")
        return NormalizedModelResponse(content=txt, provider="gemini", model_id=model_id)

    def _call_ollama(self, messages: list[dict[str, Any]], model_id: str, temperature: float, max_tokens: int) -> NormalizedModelResponse:
        url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
        payload: dict[str, Any] = {
            "model": model_id,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": 4096,
            },
        }
        try:
            with httpx.Client(timeout=settings.ollama_timeout) as client:
                r = client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
        except Exception as exc:
            raise ModelGatewayError("OLLAMA_UNAVAILABLE", f"Local Ollama tutor is unreachable: {sanitize_log_text(str(exc))}", provider="ollama") from exc

        msg = data.get("message") or {}
        # Strict isolation: NEVER substitute msg['thinking'] into final student response
        raw = strip_reasoning_artifacts(msg.get("content") or "")
        if not raw:
            raise ModelGatewayError("EMPTY_OUTPUT", "Ollama produced no final student-facing answer.", provider="ollama")
        return NormalizedModelResponse(
            content=raw,
            provider="ollama",
            model_id=model_id,
            tokens_in=int(data.get("prompt_eval_count") or 0),
            tokens_out=int(data.get("eval_count") or 0),
        )

    def stream_safe_chunks(self, text: str, chunk_words: int = 12) -> Iterator[str]:
        """Yield validated final response words cleanly for SSE streaming without exposing scratchpads."""
        words = (text or "").split(" ")
        for i in range(0, len(words), chunk_words):
            yield " ".join(words[i : i + chunk_words]) + (" " if i + chunk_words < len(words) else "")


_gateway: Optional[ModelGateway] = None


def get_model_gateway() -> ModelGateway:
    global _gateway
    if _gateway is None:
        _gateway = ModelGateway()
    return _gateway
