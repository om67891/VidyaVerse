"""Private lesson master and deterministic, teacher-reviewable chapter questions.

Supports History (18 chapters) plus generalized multimedia chapters for
Mathematics (Ch 1-2) and English (Ch 1-2).
"""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import random
import re
import wave

from backend.config import settings

ROOT = Path(__file__).resolve().parents[3]
MASTER = ROOT / "backend/content/history.json"
CONTENT_ROOT = ROOT / "content"
CONTENT_CH = ROOT / "content/history/chapters"
PUBLIC = ROOT / "frontend/public/learning"
LESSON_ASSETS_ROOT = ROOT / "frontend/public/lesson-assets"
LESSON_ASSETS = LESSON_ASSETS_ROOT / "history"
AUDIO = ROOT / "data/narration"

MULTIMEDIA_SUBJECTS = ("history", "mathematics", "english", "marathi", "evs1")


def validate(master):
    if master["standard"] != 4 or master["subject_id"] != "history":
        raise ValueError("Wrong curriculum")
    if len(master["chapters"]) != 18:
        raise ValueError("Incomplete History book")
    ids = set()
    out = {}
    for i, c in enumerate(master["chapters"], 1):
        if c["id"] != f"history_chapter_{i:02d}" or i != c["number"] or len(c["scenes"]) < 1:
            raise ValueError("Invalid chapter identity")
        for n, s in enumerate(c["scenes"], 1):
            if s["id"] in ids or not re.fullmatch(c["id"] + r"_s\d{2,3}", s["id"]) or s["order"] != n:
                raise ValueError("Invalid scene identity")
            ids.add(s["id"])
            if (
                not s["image_brief"].strip()
                or not s["narration"].strip()
                or " ".join(x["text"] for x in s["caption_segments"]) != s["narration"]
            ):
                raise ValueError(s["id"])
            for field in ("image_path", "audio_path"):
                if not re.fullmatch("history/" + c["id"] + "/" + s["id"] + r"\.(webp|mp3)", s[field]):
                    raise ValueError("Invalid media path")
        for q in c["checkpoints"]:
            choices = q["options"]
            if (
                q["id"] in ids
                or not re.fullmatch(c["id"] + r"_q\d+", q["id"])
                or not 1 <= q["after_scene"] <= len(c["scenes"])
                or len({x["id"] for x in choices}) != len(choices)
                or len({x["text"].strip().casefold() for x in choices}) != len(choices)
                or q["correct_option_id"] not in {x["id"] for x in choices}
            ):
                raise ValueError("Invalid question")
            ids.add(q["id"])
        c["subject_id"] = "history"
        out[c["id"]] = c
    return out


def _load_subject_authored_chapters(subject_id: str) -> dict:
    """Load generalized authored multimedia chapters from content/{subject}/manifest.json."""
    mpath = CONTENT_ROOT / subject_id / "manifest.json"
    if not mpath.is_file():
        return {}
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    out = {}
    for entry in manifest.get("chapters", []):
        cid = entry.get("chapter_id", "")
        cpath = CONTENT_ROOT / subject_id / "chapters" / cid / "chapter.json"
        if not cpath.is_file():
            continue
        doc = json.loads(cpath.read_text(encoding="utf-8"))
        scenes = []
        for s in doc.get("scenes", []):
            segs = [
                {"id": b.get("beat_id") or f"{s['scene_id']}_b{idx:02d}", "text": b["text"]}
                for idx, b in enumerate(s.get("captions", []), 1)
            ]
            narration = s.get("narration_en", "").strip()
            if not segs and narration:
                segs = [{"id": f"{s['scene_id']}_b01", "text": narration}]
            scenes.append(
                {
                    "id": s["scene_id"],
                    "order": s["order"],
                    "title": s["title"],
                    "narration": narration,
                    "narration_hi": s.get("narration_hi"),
                    "alt_text": s.get("alt_text") or s["title"],
                    "caption_segments": segs,
                    "visual_type": s.get("visual_type"),
                    "visual_data": s.get("visual_data"),
                    "objective_ids": s.get("objective_ids", []),
                    "evidence_ids": s.get("evidence_ids", []),
                }
            )
        qpath = CONTENT_ROOT / subject_id / "chapters" / cid / "quiz.json"
        quiz_count = 0
        if qpath.is_file():
            quiz_count = len(json.loads(qpath.read_text(encoding="utf-8")).get("questions", []))
        out[cid] = {
            "id": cid,
            "subject_id": subject_id,
            "number": doc.get("number", entry.get("number", 0)),
            "title": doc["title"],
            "printed_pages": doc.get("printed_pages", ""),
            "learning_objective": doc.get("learning_objective", ""),
            "review_status": doc.get("review_status", "needs_review"),
            "scenes": scenes,
            "checkpoints": doc.get("checkpoints", []),
            "quiz_count": quiz_count or doc.get("quiz_count", 10),
        }
    return out


@lru_cache
def history_chapters():
    return validate(json.loads(MASTER.read_text(encoding="utf8")))


@lru_cache
def chapters():
    merged = dict(history_chapters())
    for sub in ("mathematics", "english", "marathi", "evs1"):
        merged.update(_load_subject_authored_chapters(sub))
    return merged


def subject_of(c):
    if c.get("subject_id"):
        return c["subject_id"]
    cid = c.get("id", "")
    for sub in MULTIMEDIA_SUBJECTS:
        if cid.startswith(sub + "_chapter_"):
            return sub
    return "history"


def revision(c):
    return hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16]


def artwork_info(s, thumb=False):
    m = re.fullmatch(r"((history|mathematics|english|marathi|evs1)_chapter_\d{2})_s(\d{2,3})", s["id"])
    if m:
        cid, sub_name, num = m.group(1), m.group(2), int(m.group(3))
        sub = (
            (LESSON_ASSETS_ROOT / sub_name / cid / "thumbs" / f"scene_{num:02d}.webp")
            if thumb
            else (LESSON_ASSETS_ROOT / sub_name / cid / f"scene_{num:02d}.webp")
        )
        if sub.is_file():
            url = (
                f"/lesson-assets/{sub_name}/{cid}/thumbs/scene_{num:02d}.webp"
                if thumb
                else f"/lesson-assets/{sub_name}/{cid}/scene_{num:02d}.webp"
            )
            return url, "new_native"
    if s.get("visual_type"):
        return None, "interactive_visual"
    name = s["id"] + ("-thumb" if thumb else "") + ".webp"
    if (PUBLIC / name).is_file():
        return "/learning/" + name, "legacy_draft"
    return None, "pending"


def artwork(s, thumb=False):
    url, _ = artwork_info(s, thumb)
    return url


def media(s):
    key = s["id"]
    # 1. Check measured en-IN WAV + timing JSON first
    try:
        t_path = AUDIO / (key + ".en.timing.json")
        w_path = AUDIO / (key + ".en.wav")
        if t_path.is_file() and w_path.is_file():
            meta = json.loads(t_path.read_text(encoding="utf-8-sig"))
            with wave.open(str(w_path)) as audio:
                duration = round(1000 * audio.getnframes() / audio.getframerate())
            ends = meta.get("ends") or [c["end_ms"] for c in meta.get("cues", [])]
            if (
                meta.get("transcript") == s["narration"]
                and len(ends) == len(s["caption_segments"])
                and all(a < b for a, b in zip([0] + ends, ends))
                and abs(duration - ends[-1]) < 250
            ):
                return {
                    "audio": f"/api/reader/audio/{key}.en",
                    "ends": ends,
                    "timing_en": {
                        "duration_ms": duration,
                        "cues": meta.get("cues", []),
                        "ends": ends,
                        "voice": meta.get("voice"),
                        "language": "en-IN",
                        "timing_source": meta.get("timing_source", "measured_per_beat_pcm_concat"),
                    },
                    "audio_hi": {
                        "status": "blocked_no_hindi_voice",
                        "language": "hi-IN",
                        "url": None,
                    },
                }
    except (OSError, ValueError, TypeError, KeyError, wave.Error, EOFError):
        pass
    # 2. Legacy fallback (.json + .wav)
    try:
        meta = json.loads((AUDIO / (key + ".json")).read_text(encoding="utf-8-sig"))
        with wave.open(str(AUDIO / (key + ".wav"))) as audio:
            duration = round(1000 * audio.getnframes() / audio.getframerate())
        ends = meta["ends"]
        if (
            meta["transcript"] == s["narration"]
            and len(ends) == len(s["caption_segments"])
            and all(a < b for a, b in zip([0] + ends, ends))
            and abs(duration - ends[-1]) < 150
        ):
            return {
                "audio": "/api/reader/audio/" + key,
                "ends": ends,
                "timing_en": None,
                "audio_hi": {"status": "blocked_no_hindi_voice", "language": "hi-IN", "url": None},
            }
    except (OSError, ValueError, TypeError, KeyError, wave.Error, EOFError):
        pass
    return {"audio": None, "ends": [], "timing_en": None, "audio_hi": {"status": "blocked_no_hindi_voice", "language": "hi-IN", "url": None}}


def questions(c):
    sub = subject_of(c)
    qpath = CONTENT_ROOT / sub / "chapters" / c["id"] / "quiz.json"
    if qpath.is_file():
        qdoc = json.loads(qpath.read_text(encoding="utf-8"))
        out = []
        for q in qdoc.get("questions", []):
            opts = [o["text"] if isinstance(o, dict) else str(o) for o in q["options"]]
            out.append(
                dict(
                    question_id=q.get("id") or q.get("question_id"),
                    question_number=q["question_number"],
                    slide_id=c["scenes"][0]["id"],
                    slide_number=1,
                    source_pages=[c["printed_pages"]],
                    prompt=q["prompt"],
                    options=opts,
                    correct_index=q["correct_index"],
                    explanation=q["explanation"],
                    difficulty=q.get("difficulty", "medium"),
                    objective_ids=q.get("objective_ids", []),
                    evidence_ids=q.get("evidence_ids", []),
                )
            )
        if len(out) == 10:
            return out
    # Legacy fallback if quiz.json missing (History only)
    words = lambda t: re.findall(r"\b[A-Za-z]{5,}\b", t)
    pool = sorted(set(w.lower() for s in c["scenes"] for w in words(s["narration"])))
    items = []
    rng = random.Random(revision(c))
    for n in range(3):
        for s in c["scenes"]:
            seg = s["caption_segments"]
            if n >= len(seg):
                continue
            text = seg[n]["text"]
            tokens = words(text)
            if not tokens:
                continue
            key = max(tokens, key=len)
            options = rng.sample([w for w in pool if w != key.lower()], 3) + [key.lower()]
            rng.shuffle(options)
            items.append(
                dict(
                    question_id=s["id"] + str(n),
                    question_number=len(items) + 1,
                    slide_id=s["id"],
                    slide_number=s["order"],
                    source_pages=[c["printed_pages"]],
                    prompt=text.replace(key, "____", 1),
                    options=options,
                    correct_index=options.index(key.lower()),
                    explanation=text,
                )
            )
            if len(items) == 10:
                return items
    raise ValueError("Insufficient authored text")


def reviewed(conn, c):
    return bool(
        conn.execute(
            "SELECT 1 FROM reader_reviews WHERE chapter=? AND version=?",
            (c["id"], revision(c)),
        ).fetchone()
    )


def progress(conn, uid, c):
    rows = conn.execute(
        """SELECT scene,MAX(done) AS done,MAX(rowid) AS latest FROM reader_events
        WHERE student=? AND chapter=? AND version=? GROUP BY scene ORDER BY latest""",
        (uid, c["id"], revision(c)),
    ).fetchall()
    seen = [r["scene"] for r in rows]
    done = [r["scene"] for r in rows if r["done"]]
    last = seen[-1] if seen else c["scenes"][0]["id"]
    return dict(
        visited=seen,
        done=done,
        last=last,
        unlocked=len(done) == len(c["scenes"]),
        reviewed=reviewed(conn, c),
    )
