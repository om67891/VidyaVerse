"""Read-only smoke test for Standard IV History reader adapter & API privacy.

Verifies on a disposable SQLite copy (never mutates data/production.db):
  - Auth gating (unauth blocked, student blocked from faculty review)
  - /api/reader/lesson/history_chapter_01 (6 scenes, real WebPs, EN WAV + measured timings, HI script, HI audio blocker)
  - /api/reader/lesson/history_chapter_18 (15 scenes, EN WAV + timings, honest null artwork)
  - Zero leakage of correct_option_id, explanation, feedback, or private prompt paths
  - /api/reader/audio/{sid}.en streams valid WAV; path traversal blocked
  - /api/reader/review/{cid} returns 10 non-cloze textbook-grounded MCQs
  - /api/reader/lesson/{cid}/check/{qid}/{opt} grades accurately server-side
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Point SQLite DB at a disposable temp copy before importing app modules
SCRATCH = Path(r"C:\Users\spyte\.gemini\antigravity\brain\2c0ce469-6bb2-4c41-b225-8e9b0bd2cb1c\scratch")
SCRATCH.mkdir(parents=True, exist_ok=True)
TMP_DB = SCRATCH / "reader_smoke.db"
shutil.copy2(ROOT / "data" / "production.db", TMP_DB)

os.environ["DATABASE_PATH"] = str(TMP_DB)

from fastapi.testclient import TestClient
from backend.main import app
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import require_student, require_faculty, require_user


def _mock_student() -> UserProfile:
    return UserProfile(
        user_id="smoke_student_1",
        username="student",
        display_name="Demo Student",
        role="student",
        school_id="demo_school",
        standard=4,
        board_id="maharashtra_ssc",
        preferred_language="en",
        is_admin=False,
        is_active=True,
    )


def _mock_faculty() -> UserProfile:
    return UserProfile(
        user_id="smoke_faculty_1",
        username="faculty",
        display_name="Demo Faculty",
        role="faculty",
        school_id="demo_school",
        standard=4,
        board_id="maharashtra_ssc",
        preferred_language="en",
        is_admin=False,
        is_active=True,
    )


def main() -> None:
    results = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        results.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    client = TestClient(app)

    # 1. Unauthenticated blocked
    r_unauth = client.get("/api/reader/lesson/history_chapter_01")
    check("unauth_lesson_blocked", r_unauth.status_code in (401, 403), r_unauth.status_code)

    # 2. Student-authenticated checks
    app.dependency_overrides[require_student] = _mock_student
    app.dependency_overrides[require_user] = _mock_student

    r_fac_block = client.get("/api/reader/review")
    check("student_blocked_from_faculty_review", r_fac_block.status_code in (401, 403), r_fac_block.status_code)

    r1 = client.get("/api/reader/lesson/history_chapter_01")
    check("ch01_lesson_200", r1.status_code == 200, r1.status_code)
    d1 = r1.json()
    raw1 = json.dumps(d1)
    check("ch01_6_scenes", len(d1.get("scenes", [])) == 6, len(d1.get("scenes", [])))
    check("ch01_all_art_real", all(s.get("image", "").startswith("/lesson-assets/history/history_chapter_01/scene_") for s in d1["scenes"]), [s.get("image") for s in d1["scenes"]])
    check("ch01_all_en_audio_real", all(s.get("audio") == f"/api/reader/audio/{s['id']}.en" and s.get("timing_en", {}).get("duration_ms", 0) > 1000 for s in d1["scenes"]), "6/6 EN audio+timings")
    check("ch01_hi_script_and_blocker", all(s.get("narration_hi") and s.get("audio_hi", {}).get("status") == "blocked_no_hindi_voice" for s in d1["scenes"]), "6/6 HI scripts + honest blocker")
    check("ch01_no_key_or_prompt_leak", (
        "correct_option_id" not in raw1
        and "correct_index" not in raw1
        and "prompt_file" not in raw1
        and '"explanation"' not in raw1
        and '"feedback"' not in raw1
    ), "clean public allowlist")
    check("ch01_10_checks", len(d1.get("checks", [])) == 10, len(d1.get("checks", [])))
    check("ch01_no_cloze_blanks", all("____" not in (c.get("question") or "") for c in d1["checks"]), "non-cloze")

    # Verify Ch 18
    r18 = client.get("/api/reader/lesson/history_chapter_18")
    check("ch18_lesson_200", r18.status_code == 200, r18.status_code)
    d18 = r18.json()
    check("ch18_15_scenes", len(d18.get("scenes", [])) == 15, len(d18.get("scenes", [])))
    check("ch18_all_en_audio_real", all(s.get("audio") == f"/api/reader/audio/{s['id']}.en" for s in d18["scenes"]), "15/15 EN audio")
    check("ch18_new_art_absent_legacy_fallback_only", (
        all(s.get("image") is None for s in d18["scenes"][8:])
        and all((s.get("image") or "").startswith("/learning/") for s in d18["scenes"][:8])
    ), "scenes 9-15 honestly None; scenes 1-8 legacy fallback intact")
    check("ch18_10_checks", len(d18.get("checks", [])) == 10, len(d18.get("checks", [])))

    # Audio stream + traversal guard
    ra = client.get("/api/reader/audio/history_chapter_01_s01.en")
    check("audio_stream_wav_200", ra.status_code == 200 and ra.headers.get("content-type", "").startswith("audio/wav") and ra.content[:4] == b"RIFF", (ra.status_code, len(ra.content)))
    r_bad1 = client.get("/api/reader/audio/..%2F..%2F.env")
    r_bad2 = client.get("/api/reader/audio/history_chapter_01_s01.hi")
    check("audio_traversal_and_hi_404", r_bad1.status_code in (400, 404) and r_bad2.status_code == 404, (r_bad1.status_code, r_bad2.status_code))

    # Server-side quiz grading
    quiz_private = json.loads((ROOT / "content/history/chapters/history_chapter_01/quiz.json").read_text(encoding="utf-8"))
    q0 = quiz_private["questions"][0]
    right_id = q0["correct_option_id"]
    wrong_id = next(o["id"] for o in q0["options"] if o["id"] != right_id)
    rc_ok = client.post(f"/api/reader/lesson/history_chapter_01/check/{q0['id']}/{right_id}")
    rc_no = client.post(f"/api/reader/lesson/history_chapter_01/check/{q0['id']}/{wrong_id}")
    check("server_side_quiz_grading", (
        rc_ok.status_code == 200 and rc_ok.json().get("correct") is True and bool(rc_ok.json().get("feedback"))
        and rc_no.status_code == 200 and rc_no.json().get("correct") is False
    ), (rc_ok.json(), rc_no.json()))

    # 3. Faculty review endpoint returns 10 textbook-grounded MCQs
    app.dependency_overrides[require_faculty] = _mock_faculty
    rf = client.get("/api/reader/review/history_chapter_01")
    check("faculty_review_200", rf.status_code == 200, rf.status_code)
    fqs = rf.json().get("questions", [])
    check("faculty_review_10_noncloze_mcqs", len(fqs) == 10 and all("____" not in q["prompt"] and len(q["options"]) == 4 for q in fqs), len(fqs))

    app.dependency_overrides.clear()
    try:
        TMP_DB.unlink(missing_ok=True)
    except OSError:
        pass

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = len(results) - passed
    print(json.dumps({"passed": passed, "failed": failed, "results": results}, indent=2))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
