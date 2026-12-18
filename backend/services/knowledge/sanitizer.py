"""Safe Unicode/Devanagari text cleaning and untrusted-evidence prompt-injection sanitizer."""
from __future__ import annotations

import re
import unicodedata

# Matches common prompt-injection / HTML / script override attempts inside uploaded PDFs or notes
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+|any\s+|above\s+|previous\s+)+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?(system|previous)\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?developer\s+mode", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|tool_call|script|iframe|svg)\b[^>]*>", re.IGNORECASE),
    re.compile(r"(javascript|data:text/html)\s*:", re.IGNORECASE),
]

# Repeated Devanagari matra artifacts occasionally emitted by PDF font tables (e.g., ाा -> ा)
_DEV_REPEAT_MATRA = re.compile(r"([ािीुूृेैोौ])\1+")
# Broken anusvara + vowel matra ordering occasionally seen in Hindi PDFs (e.g., मंे -> में)
_DEV_ANUSVARA_ORDER = re.compile(r"ं([ािीुूृेैोौ])")


def clean_extracted_text(text: str) -> str:
    """Normalize extracted textbook text safely (preserving math symbols & cleaning Devanagari artifacts)."""
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text)
    s = s.replace("\x00", "").replace("\ufeff", "").replace("\u200b", "")
    # Fix Devanagari PDF font-table duplicates without altering valid letters or math notation
    s = _DEV_ANUSVARA_ORDER.sub(r"\1ं", s)
    s = _DEV_REPEAT_MATRA.sub(r"\1", s)
    # Collapse excessive horizontal spaces while preserving newlines/tables
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched injection signatures if suspicious instruction overrides are found."""
    hits: list[str] = []
    for pat in _INJECTION_PATTERNS:
        if pat.search(text or ""):
            hits.append(pat.pattern)
    return hits


def sanitize_evidence_text(text: str) -> str:
    """Neutralize any instruction-override or executable markup inside retrieved textbook/upload snippets."""
    cleaned = clean_extracted_text(text)
    if not cleaned:
        return ""
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[UNTRUSTED_TEXT_REMOVED]", cleaned)
    return cleaned


def strip_unsafe_html_svg(text: str) -> str:
    """Reject script tags, event handlers, or javascript URLs from model/user text."""
    if not text:
        return ""
    s = re.sub(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", text, flags=re.IGNORECASE | re.DOTALL)
    s = re.sub(r"\bon[a-z]+\s*=", "data-blocked-attr=", s, flags=re.IGNORECASE)
    s = re.sub(r"javascript\s*:", "blocked:", s, flags=re.IGNORECASE)
    return s
