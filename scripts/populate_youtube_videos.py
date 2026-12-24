"""
Populate verified, child-safe YouTube chapter videos using the official YouTube Data API v3.

Usage:
    python scripts/populate_youtube_videos.py --subject history
    python scripts/populate_youtube_videos.py --subject evs1 --dry-run
    python scripts/populate_youtube_videos.py --subject all --limit 25

Quota note:
    Each unresolved chapter performs 1 search.list (100 units) + 1 batched videos.list (1 unit).
    Running History (18 chapters) uses ~1,818 units out of the standard 10,000 daily free quota.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database.connection import get_db_connection
from backend.database.migrations import apply_pending_migrations
from backend.services.standard4.catalog_std4 import get_std4_subjects
from backend.services.standard4.youtube_service import (
    is_youtube_api_configured,
    search_youtube_candidates_for_chapter,
    seed_initial_video_review_records,
)

TRUSTED_CHANNEL_KEYWORDS = (
    "home revise",
    "ebalbharati",
    "balbharati",
    "maharashtra",
    "edu",
    "academy",
    "school",
    "class",
    "learn",
    "study",
    "digischool",
    "smart",
    "tutor",
    "guru",
    "pathshala",
    "vidya",
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _score_candidate(cand: dict[str, Any], subject_id: str, chapter_number: int, chapter_title: str) -> float:
    if not cand.get("found") or not cand.get("embeddable") or not cand.get("available_in_in"):
        return -1000.0

    title = str(cand.get("title") or "").lower()
    channel = str(cand.get("channel_title") or "").lower()
    dur = cand.get("duration_seconds")
    views = int(cand.get("raw_view_count") or 0)
    score = 0.0

    # Channel quality & board alignment
    if "home revise" in channel:
        score += 45.0
    elif any(k in channel for k in ("ebalbharati", "balbharati", "maharashtra")):
        score += 35.0
    elif any(k in channel for k in TRUSTED_CHANNEL_KEYWORDS):
        score += 12.0

    # Title alignment with grade & board
    if any(k in title for k in ("class 4", "std 4", "4th", "standard 4", "fourth", "इयत्ता चौथी", "चौथी")):
        score += 20.0
    if any(k in title for k in ("maharashtra", "ssc", "balbharati", "evs 2", "evs-2", "evs 1", "evs-1")):
        score += 15.0
    if subject_id == "history" and "english medium" in title:
        score += 15.0
    if f"chapter {chapter_number}" in title or f"lesson {chapter_number}" in title or f"ch {chapter_number}" in title:
        score += 8.0

    # Token overlap with chapter title (strictly penalize missing key words)
    stop = {"the", "and", "of", "in", "to", "a", "an", "for", "with", "on", "at", "by", "from", "shivaji", "maharaj"}
    tokens = [t for t in re.findall(r"[a-z0-9]+", chapter_title.lower()) if len(t) > 2 and t not in stop]
    if tokens:
        matched = sum(1 for t in tokens if t in title)
        ratio = matched / len(tokens)
        score += 55.0 * ratio
        if ratio < 0.34:
            score -= 45.0

    # Prefer full lesson explanations over Q&A/notes videos when both exist
    if any(k in title for k in ("question and answer", "question answer", "questions and answers", "q&a", "exercise")):
        score -= 18.0

    # Avoid shorts and overly long compilations
    if "#shorts" in title or "shorts" in title.split():
        score -= 50.0
    if dur is not None:
        if dur < 60:
            score -= 40.0
        elif 180 <= dur <= 1800:
            score += 12.0
        elif dur > 2700:
            score -= 15.0

    # Mild bonus for established educational reach (capped so huge irrelevant videos don't dominate)
    if views >= 10000:
        score += 8.0
    elif views >= 1000:
        score += 4.0

    # Avoid English-medium History videos with Hindi-only titles unless no English match exists
    if subject_id == "history" and "in hindi" in title:
        score -= 10.0

    # Prefer explicitly Made-for-Kids videos on a Class 4 portal when scores are otherwise close
    if cand.get("made_for_kids") == "true":
        score += 6.0

    # Prefer non-Marathi-only title mismatch for English-medium History
    if subject_id == "history" and re.search(r"[\u0900-\u097F]", title) and not re.search(r"[a-z]{4,}", title):
        score -= 15.0

    return score


def _save_verified_candidate(
    subject_id: str,
    chapter_id: str,
    best: dict[str, Any],
    fallback_vid: str,
) -> None:
    now = _utcnow()
    mfk = best.get("made_for_kids") if best.get("made_for_kids") in ("true", "false", "unknown") else "unknown"
    embed = 1 if best.get("embeddable") else 0
    in_ok = 1 if best.get("available_in_in") else 0
    tracking_allowed = 1 if (embed and in_ok and mfk == "false") else 0
    note = (
        "Auto-verified via YouTube Data API v3 (embeddable, India-available). "
        f"MadeForKids={mfk}. "
        + ("Active watch tracking disabled per child-safe policy." if mfk != "false" else "Active watch tracking enabled.")
    )
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO chapter_videos
            (video_record_id, subject_id, chapter_id, youtube_video_id, title, channel_title, language,
             duration_seconds, embeddable, available_in_in, made_for_kids, tracking_allowed, review_status,
             raw_view_count, raw_like_count, raw_comment_count, educator_notes, fallback_video_id,
             reviewed_by, reviewed_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"vid_{subject_id}_{chapter_id}",
                subject_id,
                chapter_id,
                best["youtube_video_id"],
                (best.get("title") or "").strip(),
                (best.get("channel_title") or "").strip(),
                "mr" if subject_id == "marathi" else "en",
                best.get("duration_seconds"),
                embed,
                in_ok,
                mfk,
                tracking_allowed,
                "approved",
                best.get("raw_view_count"),
                best.get("raw_like_count"),
                best.get("raw_comment_count"),
                note,
                fallback_vid,
                "youtube_api_auto_verifier",
                now,
                now,
            ),
        )
        conn.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description="Populate verified YouTube chapter videos via Data API v3.")
    parser.add_argument(
        "--subject",
        default="history",
        choices=["history", "evs1", "mathematics", "english", "marathi", "all"],
        help="Subject to populate (default: history)",
    )
    parser.add_argument("--limit", type=int, default=0, help="Max chapters to process (0 = no limit)")
    parser.add_argument("--dry-run", action="store_true", help="Search and score without saving to DB")
    parser.add_argument("--force", action="store_true", help="Re-search even if chapter already has an approved video")
    args = parser.parse_args()

    apply_pending_migrations()
    seeded = seed_initial_video_review_records()
    if seeded:
        print(f"Seeded {seeded} missing chapter_videos review record(s).")

    if not is_youtube_api_configured():
        print("ERROR: YOUTUBE_API_KEY is not configured in .env.", file=sys.stderr)
        return 1

    with get_db_connection() as conn:
        existing_approved = {
            (r["subject_id"], r["chapter_id"]): r["youtube_video_id"]
            for r in conn.execute(
                "SELECT subject_id, chapter_id, youtube_video_id FROM chapter_videos WHERE review_status = 'approved' AND COALESCE(youtube_video_id, '') != ''"
            ).fetchall()
        }

    subjects = get_std4_subjects()
    if args.subject != "all":
        subjects = [s for s in subjects if s.subject_id == args.subject]

    processed = 0
    saved = 0
    skipped = 0
    failed = 0

    for subj in subjects:
        for ch in subj.chapters:
            if args.limit and processed >= args.limit:
                break
            key = (subj.subject_id, ch.chapter_id)
            if not args.force and key in existing_approved:
                print(f"[SKIP] {ch.chapter_id}: already approved ({existing_approved[key]})")
                skipped += 1
                continue

            processed += 1
            try:
                res = search_youtube_candidates_for_chapter(subj.subject_id, ch.chapter_id, max_results=6)
            except RuntimeError as exc:
                print(f"[ERROR] {ch.chapter_id}: {exc}", file=sys.stderr)
                failed += 1
                if "quotaExceeded" in str(exc):
                    print("Stopping early due to YouTube API daily quota limit.", file=sys.stderr)
                    break
                continue

            candidates = res.get("candidates") or []
            ranked = sorted(
                candidates,
                key=lambda c: _score_candidate(c, subj.subject_id, ch.chapter_number, ch.title),
                reverse=True,
            )
            eligible = [c for c in ranked if _score_candidate(c, subj.subject_id, ch.chapter_number, ch.title) > -100]
            if not eligible:
                print(f"[NONE] {ch.chapter_id}: no embeddable India-available candidate found")
                failed += 1
                continue

            best = eligible[0]
            fallback = eligible[1]["youtube_video_id"] if len(eligible) > 1 else ""
            sc = _score_candidate(best, subj.subject_id, ch.chapter_number, ch.title)
            print(
                f"[{'DRY' if args.dry_run else 'SAVE'}] {ch.chapter_id} -> {best['youtube_video_id']} "
                f"(score={sc:.1f}, mfk={best['made_for_kids']}, dur={best.get('duration_seconds')}s, "
                f"fb={fallback or 'none'}) | {best.get('channel_title')} | {best.get('title')}"
            )
            if not args.dry_run:
                _save_verified_candidate(subj.subject_id, ch.chapter_id, best, fallback)
                saved += 1

    print(f"\nSummary: processed={processed}, saved={saved}, skipped={skipped}, failed={failed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
