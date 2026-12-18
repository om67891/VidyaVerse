"""Local worksheet extraction. No cloud transmission."""
from __future__ import annotations

import subprocess
import hashlib
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image
from io import BytesIO
import pymupdf

from backend.config import settings
from backend.core.security import safe_path_within, sanitize_log_text
from backend.database.connection import get_db_connection
from backend.schemas_v2 import UserProfile
from backend.services.knowledge.sanitizer import clean_extracted_text

ALLOWED_MIME_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024


def upload_and_extract_attachment(
    user: UserProfile,
    filename: str,
    mime_type: str,
    file_bytes: bytes,
    conversation_id: str | None = None,
) -> dict[str, Any]:
    if mime_type not in ALLOWED_MIME_TYPES:
        raise ValueError(f"Unsupported attachment type '{mime_type}'. Allowed: PNG, JPEG, WEBP, PDF.")
    if not file_bytes or len(file_bytes) > MAX_ATTACHMENT_BYTES:
        raise ValueError("Attachment must be non-empty and under 10 MB.")

    att_id = f"att_{uuid.uuid4().hex[:12]}"
    ext = ALLOWED_MIME_TYPES[mime_type]
    base_dir = settings.media_dir / "attachments" / user.user_id
    base_dir.mkdir(parents=True, exist_ok=True)
    target = safe_path_within(base_dir, f"{att_id}{ext}")
    if filename != Path(filename).name:
        raise ValueError("Invalid filename.")
    if conversation_id:
        with get_db_connection() as conn:
            if not conn.execute("SELECT 1 FROM conversations WHERE conversation_id=? AND user_id=? AND is_deleted=0", (conversation_id, user.user_id)).fetchone():
                raise ValueError("Invalid conversation.")
    if mime_type != "application/pdf":
        try:
            with Image.open(BytesIO(file_bytes)) as im:
                if im.width * im.height > 16000000 or Image.MIME.get(im.format) != mime_type:
                    raise ValueError
                im.verify()
        except Exception as exc:
            raise ValueError("Invalid or oversized image.") from exc
    sha = hashlib.sha256(file_bytes).hexdigest()

    extracted_text = ""
    extraction_method = "none"
    uncertainty_note = ""

    if mime_type == "application/pdf":
        try:
            with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
                if not doc.is_pdf or doc.needs_pass or len(doc) > 100:
                    raise ValueError
                pages = [(i+1, clean_extracted_text(page.get_text() or "")[:5000]) for i,page in enumerate(doc)]
            extracted_text = "\n\n".join(f"Page {i}\n{t}" for i,t in pages if t)
            extraction_method = "pymupdf"
        except Exception as exc:
            raise ValueError("Invalid, encrypted or oversized PDF.") from exc
    elif shutil.which("tesseract"):
        try:
            result = subprocess.run(["tesseract","stdin","stdout"], input=file_bytes, capture_output=True, timeout=15, check=True)
            extracted_text = clean_extracted_text(result.stdout.decode("utf8"))
            extraction_method = "tesseract_cli"
        except (OSError, subprocess.SubprocessError):
            extraction_method = "unavailable"
    else:
        extraction_method = "unavailable"
    if not extracted_text:
        uncertainty_note = "No text extracted. Please type the problem."
    target.write_bytes(file_bytes)
    now = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO attachments (attachment_id, user_id, conversation_id, filename, mime_type, size_bytes, sha256, storage_path, ocr_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (att_id, user.user_id, conversation_id, filename[:160], mime_type, len(file_bytes), sha, str(target), extracted_text, now),
        )
        conn.commit()

    return {
        "attachment_id": att_id,
        "filename": filename[:160],
        "mime_type": mime_type,
        "size_bytes": len(file_bytes),
        "extraction_method": extraction_method,
        "extracted_text": extracted_text,
        "uncertainty_note": uncertainty_note,
    }


def get_attachment_for_user(user: UserProfile, attachment_id: str) -> dict[str, Any]:
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM attachments WHERE attachment_id = ?", (attachment_id,)).fetchone()
        if not row:
            raise FileNotFoundError("Attachment not found.")
        if row["user_id"] != user.user_id and not (user.is_admin or user.role == "admin"):
            raise PermissionError("Access denied to this attachment.")
        return {k: row[k] for k in row.keys() if k != "storage_path"}
