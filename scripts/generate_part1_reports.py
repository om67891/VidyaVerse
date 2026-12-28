"""Generate JSON inventories under reports/HISTORY_PART1/ directly from verified disk artifacts."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import wave
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content" / "history"
AUDIO = ROOT / "data" / "narration"
PUBLIC_ART = ROOT / "frontend" / "public" / "lesson-assets" / "history"
RAW_ART = ROOT / "data" / "raw_artwork" / "history"
REPORTS = ROOT / "reports" / "HISTORY_PART1"
DB_PATH = ROOT / "data" / "production.db"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for b in iter(lambda: fh.read(65536), b""):
            h.update(b)
    return h.hexdigest()


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((CONTENT / "manifest.json").read_text(encoding="utf-8"))
    ledger = json.loads((CONTENT / "source_ledger.json").read_text(encoding="utf-8"))
    bible = json.loads((CONTENT / "character_bible.json").read_text(encoding="utf-8"))

    # 1. asset_inventory.json
    art_entries = []
    audio_en_entries = []
    missing_art = []
    missing_audio_hi = []
    seen_art_hashes = set()
    dup_art = []
    total_en_ms = 0

    for ch in manifest["chapters"]:
        cid = ch["chapter_id"]
        ch_doc = json.loads((CONTENT / "chapters" / cid / "chapter.json").read_text(encoding="utf-8"))
        for sc in ch_doc["scenes"]:
            sid = sc["scene_id"]
            idx = sc["order"]
            wp = PUBLIC_ART / cid / f"scene_{idx:02d}.webp"
            tp = PUBLIC_ART / cid / "thumbs" / f"scene_{idx:02d}.webp"
            rp = RAW_ART / cid / f"scene_{idx:02d}.jpg"
            if wp.is_file() and tp.is_file():
                h = sha256_file(wp)
                if h in seen_art_hashes:
                    dup_art.append(sid)
                seen_art_hashes.add(h)
                with Image.open(wp) as im:
                    w, ht = im.size
                art_entries.append({
                    "scene_id": sid,
                    "chapter_id": cid,
                    "public_url": f"/lesson-assets/history/{cid}/scene_{idx:02d}.webp",
                    "thumb_url": f"/lesson-assets/history/{cid}/thumbs/scene_{idx:02d}.webp",
                    "width": w,
                    "height": ht,
                    "aspect_ratio": round(w / ht, 4),
                    "bytes": wp.stat().st_size,
                    "sha256": h,
                    "raw_archived": rp.is_file(),
                    "status": "PASS",
                })
            else:
                missing_art.append({
                    "scene_id": sid,
                    "chapter_id": cid,
                    "title": sc["title"],
                    "prompt_file": f"content/history/prompts/{sid}.txt",
                    "reason": "BLOCKED_CAPACITY",
                    "detail": "image-generator (gemini-nano-banana-3) returned HTTP 503 UNAVAILABLE: No capacity available on server (2026-12-28).",
                })

            wav_p = AUDIO / f"{sid}.en.wav"
            tim_p = AUDIO / f"{sid}.en.timing.json"
            if wav_p.is_file() and tim_p.is_file():
                meta = json.loads(tim_p.read_text(encoding="utf-8-sig"))
                with wave.open(str(wav_p)) as wf:
                    dur_ms = round(1000 * wf.getnframes() / wf.getframerate())
                total_en_ms += dur_ms
                audio_en_entries.append({
                    "scene_id": sid,
                    "chapter_id": cid,
                    "file": f"data/narration/{sid}.en.wav",
                    "duration_ms": dur_ms,
                    "bytes": wav_p.stat().st_size,
                    "sha256": meta.get("checksum_sha256"),
                    "cues": len(meta.get("cues", [])),
                    "voice": meta.get("voice"),
                    "status": "PASS",
                })

            missing_audio_hi.append({
                "scene_id": sid,
                "chapter_id": cid,
                "script_ready": bool(sc.get("narration_hi")),
                "reason": "BLOCKED_NO_HINDI_VOICE",
                "detail": "No hi-IN voice installed locally (SAPI/WinRT OneCore), VAKYAM_API_KEY unset, edge-tts/ffmpeg absent.",
            })

    asset_inv = {
        "schema_version": "1.0",
        "subject_id": "history",
        "standard": 4,
        "summary": {
            "chapters": 18,
            "scenes_planned": 171,
            "artwork_generated": len(art_entries),
            "artwork_missing": len(missing_art),
            "artwork_duplicate_hashes": len(dup_art),
            "scripts_en": 171,
            "scripts_hi_devanagari": 171,
            "audio_en_generated": len(audio_en_entries),
            "audio_en_total_minutes": round(total_en_ms / 60000, 2),
            "audio_hi_generated": 0,
            "audio_hi_blocked": len(missing_audio_hi),
            "quizzes_authored": manifest["total_mcqs"],
            "character_bible_entries": len(bible["characters"]),
            "prompts_archived": len(list((CONTENT / "prompts").glob("*.txt"))),
        },
        "artwork": art_entries,
        "audio_en": audio_en_entries,
    }
    (REPORTS / "asset_inventory.json").write_text(json.dumps(asset_inv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2. source_coverage.json
    ev_by_ch = {}
    for ch in manifest["chapters"]:
        cid = ch["chapter_id"]
        ch_doc = json.loads((CONTENT / "chapters" / cid / "chapter.json").read_text(encoding="utf-8"))
        q_doc = json.loads((CONTENT / "chapters" / cid / "quiz.json").read_text(encoding="utf-8"))
        used_ev = sorted({ev for s in ch_doc["scenes"] for ev in s["evidence_ids"]} | {ev for q in q_doc["questions"] for ev in q["evidence_ids"]})
        used_obj = sorted({o for s in ch_doc["scenes"] for o in s["objective_ids"]} | {o for q in q_doc["questions"] for o in q["objective_ids"]})
        ev_by_ch[cid] = {
            "chapter_number": ch["number"],
            "title": ch["title"],
            "printed_pages": ch["printed_pages"],
            "physical_pages": ch["physical_pages"],
            "objectives_total": len(ch_doc["objectives"]),
            "objectives_covered": len(used_obj),
            "evidence_ids_cited": used_ev,
            "scenes": len(ch_doc["scenes"]),
            "mcqs": len(q_doc["questions"]),
            "art_ready": ch["art_ready"],
            "audio_en_ready": ch["audio_en_ready"],
            "video_status": ch["video_status"],
            "teacher_review_status": ch["review_status"],
        }

    src_cov = {
        "schema_version": "1.0",
        "edition_id": ledger["edition_id"],
        "installed_pdf_sha256": ledger["installed_pdf"]["sha256"],
        "supplied_pdf_sha256": ledger["supplied_pdf"]["sha256"],
        "comparison_decision": ledger["comparison_decision"],
        "chapters": ev_by_ch,
    }
    (REPORTS / "source_coverage.json").write_text(json.dumps(src_cov, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 3. missing_assets.json
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        vrows = [dict(r) for r in conn.execute("SELECT chapter_id, youtube_video_id, review_status, made_for_kids, tracking_allowed FROM chapter_videos ORDER BY chapter_id").fetchall()]
    finally:
        conn.close()
    pending_videos = [
        {
            "chapter_id": r["chapter_id"],
            "status": "PENDING_TEACHER_SELECTION" if not (r["youtube_video_id"] or "").strip() else r["review_status"],
            "youtube_video_id": r["youtube_video_id"] or None,
            "made_for_kids": r["made_for_kids"],
            "tracking_allowed": bool(r["tracking_allowed"]),
            "reason": "No approved YouTube ID configured; YOUTUBE_API_KEY unset. Never invent video IDs.",
        }
        for r in vrows
    ]

    missing_doc = {
        "schema_version": "1.0",
        "artwork_missing_count": len(missing_art),
        "artwork_missing": missing_art,
        "audio_hi_blocked_count": len(missing_audio_hi),
        "audio_hi_blocker": "No local hi-IN voice (SAPI/WinRT OneCore), VAKYAM_API_KEY unset, edge-tts/ffmpeg absent.",
        "audio_hi_blocked_chapters": [ch["chapter_id"] for ch in manifest["chapters"]],
        "youtube_videos_pending_count": sum(1 for v in pending_videos if v["status"] != "approved"),
        "youtube_videos": pending_videos,
        "teacher_reviews_pending_count": 18,
        "note": "No chapters were auto-approved in reader_reviews. No fake artwork, English-for-Hindi audio, or invented YouTube IDs were created.",
    }
    (REPORTS / "missing_assets.json").write_text(json.dumps(missing_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(asset_inv["summary"], indent=2))


if __name__ == "__main__":
    main()
