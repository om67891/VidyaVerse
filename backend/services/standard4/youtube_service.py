"""
Server-side YouTube Discovery, Child-Safe Verification, and Active Watch Tracking.

Strict compliance:
- Never scrapes YouTube or fabricates signals (views/likes/comments/Made-for-Kids).
- Never exposes public YouTube comments to students.
- Disables tracking completely when made_for_kids != 'false' or permission is unclear ('unknown').
- Counts only real elapsed playing+visible seconds via deduplicated events (supports replay).
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.services.standard4.catalog_std4 import get_std4_chapter, get_std4_subjects

logger = logging.getLogger(__name__)


def is_youtube_api_configured() -> bool:
    return bool((settings.youtube_api_key or "").strip())


def _parse_iso8601_duration(raw: Optional[str]) -> Optional[int]:
    if not raw:
        return None
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", raw.strip())
    if not m:
        return None
    days, hours, minutes, seconds = (int(x) if x else 0 for x in m.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def _build_default_search_query(subject_id: str, chapter_title: str) -> str:
    clean_title = (chapter_title or "").strip()
    if subject_id == "history":
        return f"Maharashtra State Board Class 4 EVS 2 {clean_title}"
    if subject_id == "evs1":
        return f"Maharashtra State Board Class 4 EVS 1 {clean_title}"
    if subject_id == "mathematics":
        return f"Maharashtra State Board Class 4 Maths {clean_title}"
    if subject_id == "marathi":
        return f"Maharashtra State Board Class 4 Marathi {clean_title}"
    return f"Maharashtra State Board Class 4 English {clean_title}"


def _parse_video_item(vid: str, item: dict[str, Any]) -> dict[str, Any]:
    snip = item.get("snippet") or {}
    status = item.get("status") or {}
    cdet = item.get("contentDetails") or {}
    stats = item.get("statistics") or {}

    embeddable = bool(status.get("embeddable")) and status.get("privacyStatus") == "public"
    region = cdet.get("regionRestriction") or {}
    blocked_regions = [str(x).upper() for x in (region.get("blocked") or [])]
    allowed_regions = [str(x).upper() for x in (region.get("allowed") or [])]
    in_ok = ("IN" not in blocked_regions) and (not allowed_regions or "IN" in allowed_regions)

    mfk_raw = status.get("madeForKids")
    if mfk_raw is True:
        mfk = "true"
    elif mfk_raw is False:
        mfk = "false"
    else:
        mfk = "unknown"

    tracking_allowed = bool(embeddable and in_ok and mfk == "false")
    return {
        "found": True,
        "youtube_video_id": vid,
        "title": snip.get("title") or "",
        "channel_title": snip.get("channelTitle") or "",
        "duration_seconds": _parse_iso8601_duration(cdet.get("duration")),
        "embeddable": embeddable,
        "available_in_in": in_ok,
        "made_for_kids": mfk,
        "tracking_allowed": tracking_allowed,
        "review_status": "approved" if (embeddable and in_ok) else "blocked",
        "raw_view_count": int(stats["viewCount"]) if "viewCount" in stats else None,
        "raw_like_count": int(stats["likeCount"]) if "likeCount" in stats else None,
        "raw_comment_count": int(stats["commentCount"]) if "commentCount" in stats else None,
        "api_verified": True,
    }


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def format_hms(total_seconds: Optional[int]) -> str:
    if total_seconds is None:
        return "00:00:00"
    sec = max(0, int(total_seconds))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def extract_youtube_video_id(raw: str) -> str:
    txt = (raw or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", txt):
        return txt
    m = re.search(r"(?:v=|youtu\.be/|/embed/|/shorts/)([A-Za-z0-9_-]{11})", txt)
    return m.group(1) if m else ""


def batch_inspect_youtube_videos_official(video_ids: list[str]) -> dict[str, dict[str, Any]]:
    """
    Batch-query YouTube Data API v3 videos.list (up to 50 IDs per request) to verify
    embeddability, India availability, duration, and Made-for-Kids status with minimal quota.
    """
    clean_ids: list[str] = []
    seen: set[str] = set()
    for raw in video_ids:
        vid = extract_youtube_video_id(raw)
        if vid and vid not in seen:
            seen.add(vid)
            clean_ids.append(vid)
    if not clean_ids:
        return {}

    results: dict[str, dict[str, Any]] = {}
    api_key = (settings.youtube_api_key or "").strip()
    if api_key:
        for i in range(0, len(clean_ids), 50):
            chunk = clean_ids[i : i + 50]
            try:
                r = httpx.get(
                    "https://www.googleapis.com/youtube/v3/videos",
                    params={
                        "part": "snippet,status,contentDetails,statistics",
                        "id": ",".join(chunk),
                        "key": api_key,
                    },
                    timeout=settings.youtube_timeout,
                )
                if r.status_code == 200:
                    items = r.json().get("items") or []
                    found_ids: set[str] = set()
                    for item in items:
                        ivid = str(item.get("id") or "")
                        if ivid:
                            found_ids.add(ivid)
                            results[ivid] = _parse_video_item(ivid, item)
                    for missing in chunk:
                        if missing not in found_ids:
                            results[missing] = {
                                "found": False,
                                "youtube_video_id": missing,
                                "embeddable": False,
                                "available_in_in": False,
                                "made_for_kids": "unknown",
                                "tracking_allowed": False,
                                "review_status": "blocked",
                                "reason": "Video not found on YouTube.",
                                "api_verified": True,
                            }
                else:
                    logger.warning("YouTube videos.list returned HTTP %s: %s", r.status_code, r.text[:250])
            except Exception as exc:
                logger.warning("YouTube videos.list request failed: %s", exc)

    for vid in clean_ids:
        if vid not in results:
            results[vid] = _inspect_via_oembed(vid)
    return results


def _inspect_via_oembed(vid: str) -> dict[str, Any]:
    # Without YOUTUBE_API_KEY (or if API call fails), oEmbed verifies basic public existence/title ONLY; never guesses MadeForKids
    title = ""
    channel = ""
    oembed_ok = False
    try:
        r = httpx.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"},
            timeout=8,
        )
        if r.status_code == 200:
            d = r.json()
            title = str(d.get("title") or "")
            channel = str(d.get("author_name") or "")
            oembed_ok = True
    except Exception:
        pass

    return {
        "found": oembed_ok,
        "youtube_video_id": vid,
        "title": title,
        "channel_title": channel,
        "duration_seconds": None,
        "embeddable": oembed_ok,
        "available_in_in": oembed_ok,
        "made_for_kids": "unknown",
        "tracking_allowed": False,
        "review_status": "needs_review",
        "raw_view_count": None,
        "raw_like_count": None,
        "raw_comment_count": None,
        "api_verified": False,
    }


def inspect_youtube_video_official(video_id: str) -> dict[str, Any]:
    """
    Query YouTube Data API v3 (when YOUTUBE_API_KEY is configured) or official oEmbed
    (status/title only, leaving made_for_kids='unknown' and tracking_allowed=False).
    """
    vid = extract_youtube_video_id(video_id)
    if not vid:
        raise ValueError("Invalid YouTube video ID or URL.")
    return batch_inspect_youtube_videos_official([vid])[vid]


def search_youtube_candidates_for_chapter(
    subject_id: str,
    chapter_id: str,
    query_override: Optional[str] = None,
    max_results: int = 6,
) -> dict[str, Any]:
    """Faculty-only server-side search via official YouTube Data API v3."""
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError("Chapter not found.")
    api_key = (settings.youtube_api_key or "").strip()
    if not api_key:
        return {
            "api_configured": False,
            "candidates": [],
            "message": "YOUTUBE_API_KEY is not configured on the server. Add it to .env to search YouTube via the official Data API v3, or manually enter a reviewed Video ID.",
        }

    q = (query_override or _build_default_search_query(ch.subject_id, ch.title)).strip()
    rel_lang = "mr" if ch.subject_id == "marathi" else "en"
    sr = httpx.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={
            "part": "snippet",
            "type": "video",
            "videoEmbeddable": "true",
            "regionCode": "IN",
            "safeSearch": "strict",
            "relevanceLanguage": rel_lang,
            "maxResults": max(1, min(10, max_results)),
            "q": q,
            "key": api_key,
        },
        timeout=settings.youtube_timeout,
    )
    if sr.status_code != 200:
        detail = ""
        try:
            err_obj = sr.json().get("error") or {}
            reasons = [e.get("reason", "") for e in (err_obj.get("errors") or [])]
            detail = f" ({err_obj.get('message', '')}; {', '.join(r for r in reasons if r)})"
        except Exception:
            pass
        raise RuntimeError(f"YouTube API search returned HTTP {sr.status_code}{detail}")
    ids = [it["id"]["videoId"] for it in (sr.json().get("items") or []) if it.get("id", {}).get("videoId")]
    inspected_map = batch_inspect_youtube_videos_official(ids)
    candidates = [inspected_map[vid] for vid in ids if vid in inspected_map]
    return {"api_configured": True, "query": q, "candidates": candidates}


def seed_initial_video_review_records() -> int:
    """Create honest 'needs_review' records for imported chapters lacking a reviewed video."""
    now = _utcnow()
    inserted = 0
    with get_db_connection() as conn:
        for subj in get_std4_subjects():
            lang = "mr" if subj.subject_id == "marathi" else "en"
            for ch in subj.chapters:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO chapter_videos
                    (video_record_id, subject_id, chapter_id, youtube_video_id, title, language, embeddable, available_in_in, made_for_kids, tracking_allowed, review_status, educator_notes, updated_at)
                    VALUES (?, ?, ?, '', ?, ?, 0, 0, 'unknown', 0, 'needs_review', 'Pending faculty video verification via YouTube Data API v3 or educator review.', ?)
                    """,
                    (f"vid_{subj.subject_id}_{ch.chapter_id}", subj.subject_id, ch.chapter_id, f"{ch.title} — Classroom Video", lang, now),
                )
                if cur.rowcount:
                    inserted += 1
        conn.commit()
    return inserted


def get_chapter_video_for_student(student_id: str, subject_id: str, chapter_id: str) -> dict[str, Any]:
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError("Chapter not found.")
    now = _utcnow()
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM chapter_videos WHERE subject_id = ? AND chapter_id = ?",
            (ch.subject_id, ch.chapter_id),
        ).fetchone()
        if not row:
            rec_id = f"vid_{ch.subject_id}_{ch.chapter_id}"
            lang = "mr" if ch.subject_id == "marathi" else "en"
            conn.execute(
                """
                INSERT OR IGNORE INTO chapter_videos
                (video_record_id, subject_id, chapter_id, youtube_video_id, title, language, embeddable, available_in_in, made_for_kids, tracking_allowed, review_status, educator_notes, updated_at)
                VALUES (?, ?, ?, '', ?, ?, 0, 0, 'unknown', 0, 'needs_review', 'Pending faculty video review.', ?)
                """,
                (rec_id, ch.subject_id, ch.chapter_id, ch.title, lang, now),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM chapter_videos WHERE subject_id = ? AND chapter_id = ?",
                (ch.subject_id, ch.chapter_id),
            ).fetchone()

        vid = (row["youtube_video_id"] or "").strip()
        review_status = row["review_status"]
        embeddable = bool(row["embeddable"])
        in_ok = bool(row["available_in_in"])
        mfk = row["made_for_kids"]

        can_play = bool(vid and review_status == "approved" and embeddable and in_ok)
        # Child-directed rule: turn OFF tracking for Made for Kids OR unknown permission
        tracking_allowed = bool(can_play and mfk == "false" and row["tracking_allowed"])

        watch_sec = 0
        replay_sec = 0
        last_pos = 0.0
        if tracking_allowed and vid:
            wrow = conn.execute(
                "SELECT watched_seconds, replay_seconds, last_position_seconds FROM chapter_video_watch WHERE student_id = ? AND chapter_id = ? AND video_id = ?",
                (student_id, ch.chapter_id, vid),
            ).fetchone()
            if wrow:
                watch_sec = int(wrow["watched_seconds"])
                replay_sec = int(wrow["replay_seconds"])
                last_pos = float(wrow["last_position_seconds"])

    # Never expose public comments or raw API sentiment to children
    return {
        "subject_id": ch.subject_id,
        "chapter_id": ch.chapter_id,
        "youtube_video_id": vid if can_play else "",
        "title": row["title"] or ch.title,
        "channel_title": row["channel_title"] or "",
        "language": row["language"] or "en",
        "review_status": review_status,
        "made_for_kids": mfk,
        "tracking_allowed": tracking_allowed,
        "tracking_label": "Active watch tracking enabled" if tracking_allowed else "Tracking unavailable",
        "can_play": can_play,
        "fallback_available": bool(row["fallback_video_id"]),
        "fallback_message": (
            None
            if can_play
            else (
                "This chapter video is blocked or unavailable; please use the slides and quiz while faculty assigns a verified replacement."
                if review_status in ("blocked", "broken")
                else "A classroom video for this chapter is awaiting faculty review. You can complete all 10 slides and take the quiz anytime!"
            )
        ),
        "student_watch_seconds": watch_sec if tracking_allowed else None,
        "student_replay_seconds": replay_sec if tracking_allowed else None,
        "student_watch_hms": format_hms(watch_sec) if tracking_allowed else "Tracking unavailable",
        "last_position_seconds": last_pos if tracking_allowed else 0.0,
    }


def faculty_save_chapter_video(
    actor_user_id: str,
    subject_id: str,
    chapter_id: str,
    youtube_video_id: str,
    review_status: str = "approved",
    made_for_kids: Optional[str] = None,
    title: Optional[str] = None,
    channel_title: Optional[str] = None,
    educator_notes: str = "",
    fallback_video_id: str = "",
    verify_with_api: bool = True,
) -> dict[str, Any]:
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError("Chapter not found.")
    vid = extract_youtube_video_id(youtube_video_id)
    if not vid:
        raise ValueError("Invalid YouTube video ID or URL.")

    fb_vid = extract_youtube_video_id(fallback_video_id) if fallback_video_id else ""
    now = _utcnow()

    meta: dict[str, Any] = {}
    if verify_with_api:
        meta = inspect_youtube_video_official(vid)

    eff_title = (title or meta.get("title") or ch.title).strip()
    eff_channel = (channel_title or meta.get("channel_title") or "").strip()
    eff_duration = meta.get("duration_seconds")
    eff_mfk = made_for_kids if made_for_kids in ("true", "false", "unknown") else meta.get("made_for_kids", "unknown")
    eff_embed = 1 if (meta.get("embeddable", True) and review_status == "approved") else 0
    eff_in = 1 if (meta.get("available_in_in", True) and review_status == "approved") else 0
    eff_status = review_status
    if verify_with_api and meta.get("api_verified") and review_status == "approved" and (not eff_embed or not eff_in):
        eff_status = "blocked"
    # Strict rule: NEVER allow tracking unless explicitly confirmed made_for_kids == 'false' and approved
    eff_track = 1 if (meta.get("api_verified") and meta.get("made_for_kids")=="false" and eff_status == "approved" and eff_embed and eff_in and eff_mfk == "false") else 0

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
                f"vid_{ch.subject_id}_{ch.chapter_id}",
                ch.subject_id,
                ch.chapter_id,
                vid,
                eff_title,
                eff_channel,
                "mr" if ch.subject_id == "marathi" else "en",
                eff_duration,
                eff_embed,
                eff_in,
                eff_mfk,
                eff_track,
                eff_status,
                meta.get("raw_view_count"),
                meta.get("raw_like_count"),
                meta.get("raw_comment_count"),
                educator_notes.strip(),
                fb_vid,
                actor_user_id,
                now,
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM chapter_videos WHERE subject_id = ? AND chapter_id = ?", (ch.subject_id, ch.chapter_id)).fetchone()
    return dict(row)


def report_broken_chapter_video(subject_id: str, chapter_id: str, reason: str = "embed_error") -> dict[str, Any]:
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError("Chapter not found.")
    now = _utcnow()
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM chapter_videos WHERE subject_id = ? AND chapter_id = ?", (ch.subject_id, ch.chapter_id)).fetchone()
        if not row:
            return {"swapped": False, "review_status": "needs_review"}
        fb = (row["fallback_video_id"] or "").strip()
        if fb and fb != row["youtube_video_id"]:
            conn.execute(
                """
                UPDATE chapter_videos
                SET youtube_video_id = ?, fallback_video_id = '', review_status = 'approved',
                    educator_notes = ?, updated_at = ?
                WHERE video_record_id = ?
                """,
                (fb, f"Auto-switched to verified fallback after {reason}.", now, row["video_record_id"]),
            )
            conn.commit()
            return {"swapped": True, "new_video_id": fb, "review_status": "approved"}
        conn.execute(
            """
            UPDATE chapter_videos
            SET review_status = 'broken', tracking_allowed = 0, educator_notes = ?, updated_at = ?
            WHERE video_record_id = ?
            """,
            (f"Flagged for review ({reason}).", now, row["video_record_id"]),
        )
        conn.commit()
    return {"swapped": False, "review_status": "broken"}


def record_video_watch_event(
    student_id: str,
    subject_id: str,
    chapter_id: str,
    video_id: str,
    delta_seconds: int,
    position_seconds: float,
    is_replay: bool = False,
    client_event_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    Persist active playing+visible seconds ONLY when tracking is permitted for this video.
    Rejects Made-for-Kids or unverified videos with PermissionError.
    """
    ch = get_std4_chapter(chapter_id, subject_id)
    if not ch:
        raise ValueError("Chapter not found.")
    delta = int(delta_seconds)
    if delta <= 0 or delta > 30:
        raise ValueError("Invalid watch duration heartbeat.")

    now = _utcnow()
    with get_db_connection() as conn:
        vrow = conn.execute(
            "SELECT youtube_video_id, made_for_kids, tracking_allowed, review_status FROM chapter_videos WHERE subject_id = ? AND chapter_id = ?",
            (ch.subject_id, ch.chapter_id),
        ).fetchone()
        if (
            not vrow
            or vrow["youtube_video_id"] != video_id
            or vrow["review_status"] != "approved"
            or vrow["made_for_kids"] != "false"
            or not vrow["tracking_allowed"]
        ):
            raise PermissionError("Tracking unavailable for this video.")

        conn.execute("BEGIN IMMEDIATE")
        ev_key = f"{student_id}:{ch.chapter_id}:{video_id}:{client_event_id or uuid.uuid4().hex}"
        cur = conn.execute(
            "INSERT OR IGNORE INTO chapter_video_events (event_key, student_id, chapter_id, video_id, delta_seconds, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (ev_key, student_id, ch.chapter_id, video_id, delta, now),
        )
        if cur.rowcount > 0:
            existing = conn.execute(
                "SELECT id, watched_seconds, replay_seconds FROM chapter_video_watch WHERE student_id = ? AND chapter_id = ? AND video_id = ?",
                (student_id, ch.chapter_id, video_id),
            ).fetchone()
            rep_add = delta if is_replay else 0
            if existing:
                conn.execute(
                    """
                    UPDATE chapter_video_watch
                    SET watched_seconds = watched_seconds + ?,
                        replay_seconds = replay_seconds + ?,
                        last_position_seconds = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (delta, rep_add, float(position_seconds), now, existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO chapter_video_watch (student_id, subject_id, chapter_id, video_id, watched_seconds, replay_seconds, last_position_seconds, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (student_id, ch.subject_id, ch.chapter_id, video_id, delta, rep_add, float(position_seconds), now),
                )
        conn.commit()
        wrow = conn.execute(
            "SELECT watched_seconds, replay_seconds, last_position_seconds FROM chapter_video_watch WHERE student_id = ? AND chapter_id = ? AND video_id = ?",
            (student_id, ch.chapter_id, video_id),
        ).fetchone()
    return {
        "watched_seconds": int(wrow["watched_seconds"]),
        "replay_seconds": int(wrow["replay_seconds"]),
        "watched_hms": format_hms(int(wrow["watched_seconds"])),
        "last_position_seconds": float(wrow["last_position_seconds"]),
    }


def list_chapter_videos_for_faculty(subject_id: Optional[str] = None, only_unresolved: bool = False) -> list[dict[str, Any]]:
    seed_initial_video_review_records()
    with get_db_connection() as conn:
        sql = "SELECT * FROM chapter_videos WHERE 1=1"
        params: list[Any] = []
        if subject_id:
            sql += " AND subject_id = ?"
            params.append(subject_id)
        if only_unresolved:
            sql += " AND review_status != 'approved'"
        sql += " ORDER BY subject_id, chapter_id"
        return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
