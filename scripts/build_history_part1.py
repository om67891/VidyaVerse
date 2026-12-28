"""Deterministic canonical builder for VidyaVerse Standard IV History (Part 1).

Combines scripts/history_part1_data/batch_{01_06,07_12,13_18}.py, source_ledger.json,
character_bible.json, actual artwork on disk, and real chapter_videos rows from
data/production.db to produce:
  - content/history/manifest.json
  - content/history/chapters/history_chapter_XX/{chapter,scene_YY,quiz,video,qa}.json
  - content/history/prompts/history_chapter_XX_sYY.txt  (private only)
  - backend/content/history.json (backward-compatible adapter output for reader.py)
"""
from __future__ import annotations

import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.history_part1_data.batch_01_06 import CHAPTERS_01_06
from scripts.history_part1_data.batch_07_12 import CHAPTERS_07_12
from scripts.history_part1_data.batch_13_18 import CHAPTERS_13_18

EXPECTED_SCENE_COUNTS = {
    1: 6, 2: 12, 3: 10, 4: 10, 5: 10, 6: 9,
    7: 9, 8: 7, 9: 10, 10: 10, 11: 8, 12: 10,
    13: 8, 14: 9, 15: 7, 16: 10, 17: 11, 18: 15,
}

CONTENT_ROOT = ROOT / "content" / "history"
CH_OUT = CONTENT_ROOT / "chapters"
PROMPTS_OUT = CONTENT_ROOT / "prompts"
PUBLIC_ASSETS = ROOT / "frontend" / "public" / "lesson-assets" / "history"
RAW_ART = ROOT / "data" / "raw_artwork" / "history"
AUDIO_DIR = ROOT / "data" / "narration"
MASTER_JSON = ROOT / "backend" / "content" / "history.json"
DB_PATH = ROOT / "data" / "production.db"

ART_STYLE = (
    "Original hand-painted 2D animated storybook illustration inspired by warm gouache "
    "and watercolor textures, natural human proportions, expressive respectful faces, "
    "detailed 17th-century Maharashtrian basalt forts and tiled-roof villages, soft "
    "painterly lighting. 16:9 widescreen, NO text/logos/watermarks/baked-in captions, "
    "lower-left third reserved as calm low-detail caption safe area."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def load_chapter_videos() -> dict[str, dict]:
    if not DB_PATH.is_file():
        return {}
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT * FROM chapter_videos ORDER BY chapter_id").fetchall()
        return {r["chapter_id"]: dict(r) for r in rows}
    finally:
        conn.close()


def main() -> None:
    ledger = json.loads((CONTENT_ROOT / "source_ledger.json").read_text(encoding="utf-8"))
    bible = json.loads((CONTENT_ROOT / "character_bible.json").read_text(encoding="utf-8"))
    valid_ev = {e["evidence_id"]: e for e in ledger["evidence_entries"]}
    char_map = {c["id"]: c for c in bible["characters"]}
    video_rows = load_chapter_videos()

    all_chapters = CHAPTERS_01_06 + CHAPTERS_07_12 + CHAPTERS_13_18
    if len(all_chapters) != 18:
        raise ValueError(f"Expected 18 chapters, got {len(all_chapters)}")

    PROMPTS_OUT.mkdir(parents=True, exist_ok=True)
    CH_OUT.mkdir(parents=True, exist_ok=True)

    manifest_chapters = []
    master_chapters = []
    total_scenes = 0
    total_mcqs = 0
    total_art_ready = 0
    total_audio_en_ready = 0
    option_dist = [0, 0, 0, 0]

    for ch in all_chapters:
        num = ch["number"]
        cid = ch["chapter_id"]
        assert cid == f"history_chapter_{num:02d}", f"Bad cid {cid}"
        exp_sc = EXPECTED_SCENE_COUNTS[num]
        assert len(ch["scenes"]) == exp_sc, f"{cid}: expected {exp_sc} scenes, got {len(ch['scenes'])}"
        assert len(ch["quiz"]) == 10, f"{cid}: expected 10 MCQs, got {len(ch['quiz'])}"

        obj_ids = {o["id"] for o in ch["objectives"]}
        ch_dir = CH_OUT / cid
        ch_dir.mkdir(parents=True, exist_ok=True)

        scenes_out = []
        master_scenes = []
        ch_art_ready = 0
        ch_audio_en_ready = 0
        qa_issues = []

        for idx, sc in enumerate(ch["scenes"], 1):
            assert sc["order"] == idx, f"{cid} bad scene order {sc['order']}"
            sid = f"{cid}_s{idx:02d}"
            narration_en = " ".join(b.strip() for b in sc["beats"])
            narration_hi = sc["narration_hi"].strip()
            assert narration_en and has_devanagari(narration_hi), f"{sid}: invalid EN/HI script"
            assert sc["alt_text"].strip(), f"{sid}: missing alt_text"
            for ev_id in sc["evidence_ids"]:
                assert ev_id in valid_ev, f"{sid}: unknown evidence {ev_id}"
            for oid in sc["objective_ids"]:
                assert oid in obj_ids, f"{sid}: unknown objective {oid}"
            for ch_id in sc["character_ids"]:
                assert ch_id in char_map, f"{sid}: unknown character {ch_id}"

            # Artwork inspection (real files only — never fabricate)
            webp_path = PUBLIC_ASSETS / cid / f"scene_{idx:02d}.webp"
            thumb_path = PUBLIC_ASSETS / cid / "thumbs" / f"scene_{idx:02d}.webp"
            raw_path = RAW_ART / cid / f"scene_{idx:02d}.jpg"
            art_status = "blocked_capacity"
            image_url = None
            thumb_url = None
            art_meta = None
            if webp_path.is_file() and thumb_path.is_file():
                with Image.open(webp_path) as im:
                    w, h = im.size
                with Image.open(thumb_path) as tim:
                    tw, th = tim.size
                art_status = "generated"
                image_url = f"/lesson-assets/history/{cid}/scene_{idx:02d}.webp"
                thumb_url = f"/lesson-assets/history/{cid}/thumbs/scene_{idx:02d}.webp"
                art_meta = {
                    "width": w,
                    "height": h,
                    "aspect_ratio": round(w / h, 4),
                    "bytes": webp_path.stat().st_size,
                    "sha256": sha256_file(webp_path),
                    "thumb_width": tw,
                    "thumb_height": th,
                    "thumb_bytes": thumb_path.stat().st_size,
                    "raw_exists": raw_path.is_file(),
                }
                ch_art_ready += 1
                total_art_ready += 1

            # Audio inspection (EN WinRT WAV + timing JSON if already built)
            wav_en = AUDIO_DIR / f"{sid}.en.wav"
            timing_en = AUDIO_DIR / f"{sid}.en.timing.json"
            en_audio_status = "pending_synthesis"
            en_dur_ms = None
            if wav_en.is_file() and timing_en.is_file():
                en_audio_status = "generated"
                meta_en = json.loads(timing_en.read_text(encoding="utf-8-sig"))
                en_dur_ms = meta_en.get("duration_ms")
                ch_audio_en_ready += 1
                total_audio_en_ready += 1

            # Structured private prompt file (never exposed to public API)
            char_refs = []
            for ch_id in sc["character_ids"]:
                cinfo = char_map[ch_id]
                char_refs.append(f"- {cinfo['name']}: {cinfo['attire']}")
            prompt_lines = [
                f"SCENE_ID: {sid}",
                f"CHAPTER: {num:02d} — {ch['title']} (printed pp. {sc['printed_pages']})",
                f"SCENE_TITLE: {sc['title']}",
                f"PALETTE: {ch['visual_palette']}",
                "",
                "STYLE:",
                ART_STYLE,
                "",
                "CHARACTER_REFERENCES:",
                *(char_refs if char_refs else ["- (Environment / non-named group scene)"]),
                "",
                "VISUAL_PROMPT:",
                sc["visual_prompt"].strip(),
                "",
                "NEGATIVE_CONSTRAINTS:",
                "No text, letters, numbers, Devanagari script, banners with words, logos, watermarks, UI boxes, borders, graphic blood/violence, or modern objects.",
            ]
            (PROMPTS_OUT / f"{sid}.txt").write_text("\n".join(prompt_lines) + "\n", encoding="utf-8")

            captions = [
                {
                    "beat_id": f"{sid}_b{b_i:02d}",
                    "order": b_i,
                    "text": beat.strip(),
                    "start_ms": None,
                    "end_ms": None,
                }
                for b_i, beat in enumerate(sc["beats"], 1)
            ]

            scene_doc = {
                "scene_id": sid,
                "chapter_id": cid,
                "order": idx,
                "title": sc["title"],
                "printed_pages": sc["printed_pages"],
                "evidence_ids": sc["evidence_ids"],
                "objective_ids": sc["objective_ids"],
                "character_ids": sc["character_ids"],
                "alt_text": sc["alt_text"].strip(),
                "narration_en": narration_en,
                "narration_hi": narration_hi,
                "captions": captions,
                "captions_language": "en-IN",
                "estimated_duration_seconds": max(8, round(len(narration_en.split()) / 2.2)),
                "image": {
                    "status": art_status,
                    "url": image_url,
                    "thumb_url": thumb_url,
                    "meta": art_meta,
                },
                "audio": {
                    "en": {
                        "status": en_audio_status,
                        "language": "en-IN",
                        "voice": "Microsoft Heera",
                        "url": f"/api/reader/audio/{sid}.en" if en_audio_status == "generated" else None,
                        "duration_ms": en_dur_ms,
                    },
                    "hi": {
                        "status": "blocked_no_hindi_voice",
                        "language": "hi-IN",
                        "script_ready": True,
                        "url": None,
                        "blocker": "No hi-IN TTS voice installed locally (SAPI/WinRT OneCore), VAKYAM_API_KEY unset, edge-tts/ffmpeg absent. Per spec, English voice is never substituted for Hindi.",
                    },
                },
                "review_status": "needs_review",
                "prompt_file": f"content/history/prompts/{sid}.txt",
            }
            write_json(ch_dir / f"scene_{idx:02d}.json", scene_doc)
            scenes_out.append(scene_doc)

            # Backward-compatible scene entry for backend/content/history.json
            master_scenes.append({
                "id": sid,
                "order": idx,
                "title": sc["title"],
                "narrator": "VidyaVerse History narrator",
                "narration": narration_en,
                "narration_hi": narration_hi,
                "caption_segments": [
                    {"text": b.strip(), "start_ms": None, "end_ms": None}
                    for b in sc["beats"]
                ],
                "estimated_duration_seconds": scene_doc["estimated_duration_seconds"],
                "image_brief": sc["visual_prompt"].strip(),
                "image_path": f"history/{cid}/{sid}.webp",
                "image_status": art_status,
                "image_url": image_url,
                "thumb_url": thumb_url,
                "audio_path": f"history/{cid}/{sid}.mp3",
                "audio_status": en_audio_status,
                "alt_text": sc["alt_text"].strip(),
                "objective_ids": sc["objective_ids"],
                "evidence_ids": sc["evidence_ids"],
                "character_ids": sc["character_ids"],
                "source_scope": {
                    "printed_pages": sc["printed_pages"],
                    "granularity": "page_evidence_ledger",
                    "claim_level_review": "pending_teacher_review",
                },
            })
            total_scenes += 1

        # Deterministic option shuffling for fair A/B/C/D answer distribution
        quiz_items = []
        master_checkpoints = []
        for q_i, q in enumerate(ch["quiz"], 1):
            qid = f"{cid}_q{q_i:02d}"
            opts = list(q["options"])
            assert len(opts) == 4, f"{qid}: must have 4 options"
            assert len({o.strip().casefold() for o in opts}) == 4, f"{qid}: duplicate options"
            correct_text = opts[q["correct_index"]]
            rng = random.Random(hashlib.sha256(qid.encode()).hexdigest())
            rng.shuffle(opts)
            new_correct_idx = opts.index(correct_text)
            option_dist[new_correct_idx] += 1
            for ev_id in q["evidence_ids"]:
                assert ev_id in valid_ev, f"{qid}: unknown evidence {ev_id}"
            for oid in q["objective_ids"]:
                assert oid in obj_ids, f"{qid}: unknown objective {oid}"
            assert "____" not in q["prompt"], f"{qid}: cloze blank forbidden"

            q_opts = [{"id": f"{qid}_o{oi+1}", "text": txt} for oi, txt in enumerate(opts)]
            quiz_items.append({
                "id": qid,
                "question_number": q_i,
                "type": q["type"],
                "difficulty": q["difficulty"],
                "objective_ids": q["objective_ids"],
                "evidence_ids": q["evidence_ids"],
                "prompt": q["prompt"].strip(),
                "options": q_opts,
                "correct_option_id": q_opts[new_correct_idx]["id"],
                "correct_index": new_correct_idx,
                "explanation": q["explanation"].strip(),
                "review_status": "needs_review",
            })
            after_sc = min(len(ch["scenes"]), max(1, round((q_i / 10.0) * len(ch["scenes"]))))
            master_checkpoints.append({
                "id": qid,
                "after_scene": after_sc,
                "question": q["prompt"].strip(),
                "prompt": q["prompt"].strip(),
                "options": q_opts,
                "correct_option_id": q_opts[new_correct_idx]["id"],
                "feedback": q["explanation"].strip(),
                "explanation": q["explanation"].strip(),
                "difficulty": q["difficulty"],
                "objective_ids": q["objective_ids"],
                "evidence_ids": q["evidence_ids"],
            })
            total_mcqs += 1

        # Real YouTube video row from DB (zero invented IDs)
        vrow = video_rows.get(cid, {})
        vid_id = (vrow.get("youtube_video_id") or "").strip()
        made_for_kids = (vrow.get("made_for_kids") or "unknown").strip()
        video_doc = {
            "chapter_id": cid,
            "youtube_video_id": vid_id or None,
            "title": (vrow.get("title") or "") or None,
            "channel_title": (vrow.get("channel_title") or "") or None,
            "review_status": vrow.get("review_status") or "needs_review",
            "made_for_kids": made_for_kids,
            "tracking_allowed": bool(vrow.get("tracking_allowed")) and made_for_kids == "false",
            "status": "OK" if (vid_id and vrow.get("review_status") == "approved") else "PENDING_TEACHER_SELECTION",
            "note": (
                "No approved static YouTube ID configured in data/production.db chapter_videos. "
                "YOUTUBE_API_KEY is unset and Part 1 forbids inventing video IDs or enabling watch tracking unless made_for_kids=='false'."
            ) if not vid_id else "Mapped from data/production.db chapter_videos.",
        }

        chapter_doc = {
            "schema_version": "1.0",
            "chapter_id": cid,
            "number": num,
            "title": ch["title"],
            "printed_pages": f"{ch['printed_page_start']}-{ch['printed_page_end']}",
            "physical_pages": f"{ch['physical_page_start']}-{ch['physical_page_end']}",
            "visual_palette": ch["visual_palette"],
            "editorial_focus": ch["editorial_focus"],
            "objectives": ch["objectives"],
            "scene_count": len(scenes_out),
            "quiz_count": len(quiz_items),
            "review_status": "needs_review",
            "scenes": scenes_out,
        }
        quiz_doc = {
            "schema_version": "1.0",
            "chapter_id": cid,
            "visibility": "SERVER_ONLY_ANSWER_KEYS",
            "question_count": len(quiz_items),
            "questions": quiz_items,
        }
        qa_doc = {
            "chapter_id": cid,
            "scene_count_expected": exp_sc,
            "scene_count_actual": len(scenes_out),
            "quiz_count": len(quiz_items),
            "en_scripts_complete": True,
            "hi_scripts_complete": True,
            "art_ready": ch_art_ready,
            "art_missing": len(scenes_out) - ch_art_ready,
            "audio_en_ready": ch_audio_en_ready,
            "audio_hi_ready": 0,
            "audio_hi_status": "blocked_no_hindi_voice",
            "video_status": video_doc["status"],
            "teacher_review_status": "needs_review",
            "issues": qa_issues,
        }

        write_json(ch_dir / "chapter.json", chapter_doc)
        write_json(ch_dir / "quiz.json", quiz_doc)
        write_json(ch_dir / "video.json", video_doc)
        write_json(ch_dir / "qa.json", qa_doc)

        manifest_chapters.append({
            "chapter_id": cid,
            "number": num,
            "title": ch["title"],
            "printed_pages": chapter_doc["printed_pages"],
            "physical_pages": chapter_doc["physical_pages"],
            "scene_count": len(scenes_out),
            "quiz_count": len(quiz_items),
            "art_ready": ch_art_ready,
            "audio_en_ready": ch_audio_en_ready,
            "hi_script_ready": len(scenes_out),
            "audio_hi_ready": 0,
            "video_status": video_doc["status"],
            "review_status": "needs_review",
        })

        master_chapters.append({
            "id": cid,
            "number": num,
            "title": ch["title"],
            "printed_pages": chapter_doc["printed_pages"],
            "physical_pages": chapter_doc["physical_pages"],
            "learning_objective": ch["editorial_focus"],
            "visual_palette": ch["visual_palette"],
            "objectives": ch["objectives"],
            "review_status": "needs_review",
            "scenes": master_scenes,
            "checkpoints": master_checkpoints,
        })

    manifest = {
        "schema_version": "1.0",
        "subject_id": "history",
        "standard": 4,
        "edition_id": ledger["edition_id"],
        "source_id": ledger["source_id"],
        "total_chapters": len(manifest_chapters),
        "total_scenes": total_scenes,
        "total_en_scripts": total_scenes,
        "total_hi_scripts": total_scenes,
        "total_mcqs": total_mcqs,
        "artwork_ready": total_art_ready,
        "artwork_missing": total_scenes - total_art_ready,
        "audio_en_ready": total_audio_en_ready,
        "audio_hi_ready": 0,
        "audio_hi_blocker": "No hi-IN TTS voice installed locally; VAKYAM_API_KEY unset.",
        "mcq_answer_distribution": {
            "A": option_dist[0],
            "B": option_dist[1],
            "C": option_dist[2],
            "D": option_dist[3],
        },
        "chapters": manifest_chapters,
    }
    write_json(CONTENT_ROOT / "manifest.json", manifest)

    master_obj = {
        "schema_version": "2.0",
        "subject_id": "history",
        "standard": 4,
        "language": "en-IN",
        "supported_narration_languages": ["en-IN", "hi-IN"],
        "captions_language": "en-IN",
        "status": f"Part 1 canonical content built: 18 ch, {total_scenes} scenes, {total_mcqs} MCQs, {total_art_ready}/{total_scenes} art ready, {total_audio_en_ready}/{total_scenes} EN WAV ready, HI audio blocked (no local voice).",
        "source": {
            "title": ledger["title"],
            "installed_pdf_sha256": ledger["installed_pdf"]["sha256"],
            "supplied_pdf_sha256": ledger["supplied_pdf"]["sha256"],
            "front_matter_offset": ledger["installed_pdf"]["front_matter_offset"],
            "reference_type": "verified page-level evidence ledger (printed pp. 1-80 -> PDF pp. 11-90)",
        },
        "art_direction": ART_STYLE,
        "player_contract": {
            "default_mode": "manual",
            "autoplay": "advance only after actual narration ends; manual next/prev cancels prior audio",
            "captions": "English captions for both EN and HI audio using measured per-beat cues",
            "caption_panel": "lower-left dark panel; dynamic text separate from illustration",
            "subject_chat": "bottom-right: full History RAG and authorized personas",
            "video": "one approved static YouTube ID per chapter; optional; no invented IDs",
            "quiz_privacy": "server-side answer keys only; never return correct_option_id or explanation before submission",
            "progress": "record visited scenes and submitted quiz IDs; no auto-completion for skipping",
        },
        "chapters": master_chapters,
    }
    write_json(MASTER_JSON, master_obj)

    # Validate backward compatibility with reader.validate
    from backend.services.standard4.reader import validate as reader_validate
    reader_validate(master_obj)

    print(json.dumps({
        "status": "OK",
        "chapters": len(manifest_chapters),
        "scenes": total_scenes,
        "mcqs": total_mcqs,
        "art_ready": total_art_ready,
        "art_missing": total_scenes - total_art_ready,
        "audio_en_ready": total_audio_en_ready,
        "mcq_answer_distribution": manifest["mcq_answer_distribution"],
        "master_sha256": sha256_file(MASTER_JSON),
        "manifest_sha256": sha256_file(CONTENT_ROOT / "manifest.json"),
    }, indent=2))


if __name__ == "__main__":
    main()
