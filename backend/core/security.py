"""Core security, hashing, sanitization, path safety, and rate-limiting helpers."""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from fastapi import HTTPException

from backend.database.connection import get_db_connection

_PH = PasswordHasher()
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = {}

_SECRET_PATTERNS = [
    re.compile(r"(xai-[A-Za-z0-9_\-]{10,})"),
    re.compile(r"(cfut_[A-Za-z0-9_\-]{10,})"),
    re.compile(r"(AIza[A-Za-z0-9_\-]{10,})"),
    re.compile(r"(sk-[A-Za-z0-9_\-]{12,})"),
    re.compile(r"(Bearer\s+[A-Za-z0-9_\-\.]{10,})", re.IGNORECASE),
]


def hash_password(password: str) -> str:
    return _PH.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bool(_PH.verify(password_hash, password))
    except (VerifyMismatchError, VerificationError):
        return False


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def safe_path_within(base_dir: Path, target_rel: str | Path) -> Path:
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / target_rel).resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        raise HTTPException(status_code=400, detail="Invalid file path traversal attempt")
    return candidate


def sanitize_log_text(text: str) -> str:
    out = re.sub(r"gsk_[\w-]+", "[REDACTED_SECRET]", str(text or ""))
    for pat in _SECRET_PATTERNS:
        out = pat.sub("[REDACTED_SECRET]", out)
    return out


def check_rate_limit(bucket_key: str, max_per_minute: int) -> None:
    now = time.monotonic()
    cutoff = now - 60.0
    with _RATE_LOCK:
        dq = _RATE_BUCKETS.setdefault(bucket_key, deque())
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= max_per_minute:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please wait a moment before trying again.",
            )
        dq.append(now)


def record_audit_log(
    user_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None,
    status: str,
    detail: dict[str, Any] | None = None,
) -> None:
    try:
        detail_str = sanitize_log_text(json.dumps(detail or {}, ensure_ascii=False))
        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (audit_id, user_id, action, resource_type, resource_id, status, detail_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"aud_{uuid.uuid4().hex[:12]}",
                    user_id,
                    action,
                    resource_type,
                    resource_id,
                    status,
                    detail_str,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            conn.commit()
    except Exception:
        # Never crash core flows on telemetry insert error
        pass
