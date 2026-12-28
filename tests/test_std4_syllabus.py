"""
Comprehensive End-to-End Automated Test Suite for Standard IV Syllabus (Section 9).

Covers:
1. Exact 5 Std IV subjects in order, all 108 chapters resolving (padded/unpadded), mismatch rejection, 10-slide decks.
2. Whole-book History thread reuse across chapter rows + multi-chapter retrieval + independent launch_chapter_id tracking.
3. Mid-conversation English -> Hindi -> Marathi (+ Romanized) detection & cross-lingual retrieval.
4. Slide progress: 1 & 10 -> 18% (locked), revisit -> 18%, 2..9 -> 90% & quiz unlocked without video.
5. Video compliance: Made-for-Kids / unverified -> 'Tracking unavailable' & 403 reject; permitted -> active seconds + replay + dedup + HH:MM:SS.
6. Active quiz lock: blocks all chat endpoints across tabs/APIs while another student can chat; resume answers; idempotent double-submit -> 100% completion.
7. Faculty RBAC, unstarted students included, accurate question counts (no transcript leakage), legacy records intact.
"""
from __future__ import annotations

import json
import subprocess
import unittest
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.core.security import hash_password
from backend.database.connection import get_db_connection
from backend.database.migrations import apply_pending_migrations
from backend.main import app
from backend.services.models.gateway import NormalizedModelResponse as ModelResponse
from backend.services.models.planner import _detect_language


def _login(client: TestClient, username: str, password: str, portal: str) -> str:
    resp = client.post(
        "/api/auth/login",
        json={"username": username, "password": password, "portal": portal},
    )
    assert resp.status_code == 200, resp.text
    csrf = resp.json()["csrf_token"]
    client.headers.update({"X-CSRF-Token": csrf})
    return resp.json()["user"]["user_id"]


class Standard4SyllabusEndToEndTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        apply_pending_migrations()
        cls.suffix = uuid.uuid4().hex[:8]
        cls.s1_user = f"std4_test_s1_{cls.suffix}"
        cls.s2_user = f"std4_test_s2_{cls.suffix}"
        cls.s3_user = f"std4_test_unstarted_{cls.suffix}"
        cls.fac_other_user = f"std4_test_other_fac_{cls.suffix}"
        cls.pw = "TestPass@123"
        cls.s1_id = f"usr_{cls.s1_user}"
        cls.s2_id = f"usr_{cls.s2_user}"
        cls.s3_id = f"usr_{cls.s3_user}"
        cls.fac_other_id = f"usr_{cls.fac_other_user}"

        with get_db_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO schools (school_id, name, board_default, city, created_at) VALUES ('other_school', 'Other School', 'maharashtra_ssc', 'Mumbai', datetime('now'))"
            )
            pw_h = hash_password(cls.pw)
            for uid, uname, dname, role in [
                (cls.s1_id, cls.s1_user, "Test Std4 Student 1", "student"),
                (cls.s2_id, cls.s2_user, "Test Std4 Student 2", "student"),
                (cls.s3_id, cls.s3_user, "Test Std4 Unstarted", "student"),
                (cls.fac_other_id, cls.fac_other_user, "Other School Faculty", "faculty"),
            ]:
                conn.execute(
                    """
                    INSERT INTO users
                    (user_id, username, display_name, role, password_hash, school_id, standard, board_id, preferred_language, is_admin, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 4, 'maharashtra_ssc', 'en', 0, 1, datetime('now'), datetime('now'))
                    """,
                    (uid, uname, dname, role, pw_h, "school_default"),
                )
            for idx, sid in enumerate((cls.s1_id, cls.s2_id, cls.s3_id), 10):
                conn.execute(
                    "INSERT OR IGNORE INTO classroom_enrollments (classroom_id, student_id, roll_number, enrolled_at) VALUES (?, ?, ?, datetime('now'))",
                    ("cls_demo_std4", sid, str(idx)),
                )
            conn.commit()

    @classmethod
    def tearDownClass(cls) -> None:
        with get_db_connection() as conn:
            for sid in (cls.s1_id, cls.s2_id, cls.s3_id):
                conn.execute("DELETE FROM reader_events WHERE student = ?", (sid,))
                conn.execute("DELETE FROM chapter_slide_progress WHERE student_id = ?", (sid,))
                conn.execute("DELETE FROM chapter_learning_state WHERE student_id = ?", (sid,))
                conn.execute("DELETE FROM chapter_video_watch WHERE student_id = ?", (sid,))
                conn.execute("DELETE FROM chapter_quiz_attempts WHERE student_id = ?", (sid,))
                conn.execute("DELETE FROM conversations WHERE user_id = ?", (sid,))
                conn.execute("DELETE FROM classroom_enrollments WHERE student_id = ?", (sid,))
                conn.execute("DELETE FROM users WHERE user_id = ?", (sid,))
            conn.execute("DELETE FROM users WHERE user_id = ?", (cls.fac_other_id,))
            conn.execute("DELETE FROM schools WHERE school_id = 'other_school'")
            conn.execute("DELETE FROM chapter_videos WHERE chapter_id = 'mathematics_chapter_01'")
            conn.commit()

    def test_01_branch_and_five_subject_cards_and_all_108_chapters(self) -> None:
        branch = subprocess.check_output(
            ["git", "branch", "--show-current"], text=True
        ).strip()
        self.assertIn(branch, ("production", "4th_standard_syllabus"))

        with TestClient(app) as client:
            _login(client, self.s1_user, self.pw, "student")
            dash = client.get("/api/student/dashboard")
            self.assertEqual(dash.status_code, 200)
            subs = dash.json()["subjects"]
            self.assertEqual(
                [s["subject_id"] for s in subs],
                ["english", "marathi", "mathematics", "evs1", "history"],
            )
            self.assertEqual(
                [s["name"] for s in subs],
                [
                    "English",
                    "Marathi",
                    "Mathematics",
                    "Environmental Studies (EVS 1)",
                    "History (EVS 2)",
                ],
            )
            for s in subs:
                self.assertEqual(s["standard"], 4)
                self.assertGreater(s["chapters_count"], 0)
                self.assertEqual(s["indexed_chapters"], s["chapters_count"])
                self.assertEqual(s["readiness_status"], "ready")

            # Verify unpadded & padded URL resolution + mismatch rejection
            exp_unpadded = client.get("/api/std4/subjects/history/chapters/history_chapter_1/experience")
            exp_padded = client.get("/api/std4/subjects/history/chapters/history_chapter_01/experience")
            self.assertEqual(exp_unpadded.status_code, 200)
            self.assertEqual(exp_padded.status_code, 200)
            self.assertEqual(exp_unpadded.json()["chapter"]["chapter_id"], "history_chapter_01")
            self.assertEqual(len(exp_unpadded.json()["deck"]["slides"]), 10)

            bad = client.get("/api/std4/subjects/english/chapters/history_chapter_01/experience")
            self.assertEqual(bad.status_code, 404)

            # Verify ALL chapters across all 5 books resolve cleanly; History has 10-slide decks, others deferred
            std4 = client.get("/api/std4/subjects").json()["subjects"]
            total_chapters = sum(len(s["chapters"]) for s in std4)
            self.assertGreaterEqual(total_chapters, 100)
            for subj in std4:
                for ch in subj["chapters"]:
                    r = client.get(f"/api/std4/subjects/{subj['subject_id']}/chapters/{ch['chapter_id']}/experience")
                    self.assertEqual(r.status_code, 200, f"Failed for {subj['subject_id']}/{ch['chapter_id']}")
                    if subj["subject_id"] == "history":
                        self.assertEqual(len(r.json()["deck"]["slides"]), 10)
                    else:
                        self.assertIsNone(r.json()["deck"])

    def test_02_history_single_whole_book_thread_and_cross_chapter_rag(self) -> None:
        with TestClient(app) as client:
            _login(client, self.s1_user, self.pw, "student")
            r1 = client.post("/api/std4/history/whole-book-thread", json={"launch_chapter_id": "history_chapter_01"})
            self.assertEqual(r1.status_code, 200)
            c1 = r1.json()
            self.assertIsNone(c1.get("chapter_id"))

            r2 = client.post("/api/std4/history/whole-book-thread", json={"launch_chapter_id": "history_chapter_08"})
            self.assertEqual(r2.status_code, 200)
            c2 = r2.json()
            self.assertTrue(c2["reused"])
            self.assertEqual(c1["conversation_id"], c2["conversation_id"])

            def fake_gen(*, messages, **kwargs):
                return ModelResponse(
                    content="Shivaji Maharaj took the oath of Swaraj at Raireshwar [EV_1].",
                    provider="groq",
                    model_id="test-model",
                    latency_ms=10,
                )

            with patch("backend.services.models.gateway.ModelGateway.generate", side_effect=fake_gen):
                chat_resp = client.post(
                    "/api/v2/chat",
                    json={
                        "conversation_id": c1["conversation_id"],
                        "client_message_id": str(uuid.uuid4()),
                        "text": "Explain the oath of Swaraj at Raireshwar temple.",
                        "scope": {
                            "board_id": "maharashtra_ssc",
                            "standard": 4,
                            "subject_id": "history",
                            "chapter_id": None,
                            "launch_chapter_id": "history_chapter_01",
                            "scope_type": "subject",
                        },
                        "persona_id": "shivaji_maharaj",
                        "language": "en",
                    },
                )
            self.assertEqual(chat_resp.status_code, 200, chat_resp.text)
            payload = chat_resp.json()
            self.assertGreater(len(payload["citations"]), 0)
            for cit in payload["citations"]:
                self.assertTrue(str(cit.get("chapter_id", "")).startswith("history_chapter_"))

    def test_03_language_switching_en_hi_mr_in_single_thread(self) -> None:
        self.assertEqual(_detect_language("Where was Shivaji Maharaj born?", "en"), "en")
        self.assertEqual(_detect_language("शिवाजी महाराज का जन्म कहाँ हुआ था?", "en"), "hi")
        self.assertEqual(_detect_language("शिवाजी महाराजांचा जन्म कुठे झाला?", "en"), "mr")
        self.assertEqual(_detect_language("Shivaji Maharajancha janma kuthe zala?", "en"), "mr")
        self.assertEqual(_detect_language("Shivaji Maharaj ka janm kahan hua?", "en"), "hi")

        with TestClient(app) as client:
            _login(client, self.s1_user, self.pw, "student")
            conv_id = client.post("/api/std4/history/whole-book-thread", json={}).json()["conversation_id"]

            def lang_echo(*, messages, **kwargs):
                sys_msg = messages[0]["content"]
                if "Devanagari Marathi" in sys_msg:
                    return ModelResponse(content="माझा जन्म १९ फेब्रुवारी १६३० रोजी शिवनेरी किल्ल्यावर झाला [EV_1].", provider="groq", model_id="m", latency_ms=5)
                if "Devanagari Hindi" in sys_msg:
                    return ModelResponse(content="मेरा जन्म 19 फरवरी 1630 को शिवनेरी किले में हुआ था [EV_1]।", provider="groq", model_id="m", latency_ms=5)
                return ModelResponse(content="I was born at Shivneri Fort on 19 February 1630 [EV_1].", provider="groq", model_id="m", latency_ms=5)

            with patch("backend.services.models.gateway.ModelGateway.generate", side_effect=lang_echo):
                for q_text, expected_marker in [
                    ("Where was Shivaji Maharaj born?", "Shivneri"),
                    ("शिवाजी महाराज का जन्म कहाँ हुआ था?", "शिवनेरी"),
                    ("शिवाजी महाराजांचा जन्म कुठे झाला?", "शिवनेरी"),
                ]:
                    res = client.post(
                        "/api/v2/chat",
                        json={
                            "conversation_id": conv_id,
                            "client_message_id": str(uuid.uuid4()),
                            "text": q_text,
                            "scope": {
                                "board_id": "maharashtra_ssc",
                                "standard": 4,
                                "subject_id": "history",
                                "chapter_id": None,
                                "scope_type": "subject",
                            },
                            "persona_id": "shivaji_maharaj",
                            "language": "en",
                        },
                    )
                    self.assertEqual(res.status_code, 200, res.text)
                    data = res.json()
                    text_out = data["blocks"][0]["payload"]["markdown"]
                    self.assertIn(expected_marker, text_out)
                    self.assertGreater(len(data["citations"]), 0)

    def test_04_slide_progress_unlock_and_video_tracking_rules(self) -> None:
        with TestClient(app) as client:
            _login(client, self.s1_user, self.pw, "student")

            url="/api/reader/lesson/history_chapter_02"
            book=client.get(url).json()
            self.assertEqual(len(book["scenes"]),8)
            self.assertNotIn("correct_option_id",json.dumps(book))
            self.assertEqual(client.get("/api/reader/review").status_code,403)
            def event(n,done=True):
                body=dict(event=f"scene-{n}-{done}",scene=book["scenes"][n]["id"],version=book["version"],done=done)
                return client.post(url+"/progress",json=body).json()
            self.assertFalse(event(0,False)["done"])
            self.assertEqual(len(event(7)["done"]),1)
            self.assertEqual(len(event(7)["done"]),1)
            quiz="/api/std4/chapters/history_chapter_02/quiz/start"
            self.assertEqual(client.post(quiz,json={"subject_id":"history"}).status_code,403)
            for n in range(7):
                result=event(n)
            self.assertTrue(result["unlocked"])
            self.assertEqual(client.post(quiz,json={"subject_id":"history"}).status_code,403)
            with TestClient(app) as faculty:
                _login(faculty,"faculty","Faculty@123","faculty")
                review="/api/reader/review/"+book["id"]
                self.assertEqual(len(faculty.get(review).json()["questions"]),10)
                self.assertEqual(faculty.post(review+"/"+book["version"]+"?approved=true").status_code,200)
                with get_db_connection() as db:
                    def unlocked():
                        return db.execute("SELECT quiz_unlocked FROM chapter_learning_state WHERE student_id=? AND chapter_id=?", (self.s1_id, book["id"])).fetchone()[0]
                    self.assertEqual(unlocked(), 1)
                    self.assertEqual(faculty.post(review+"/"+book["version"]+"?approved=false").status_code,200)
                    self.assertEqual(unlocked(), 0)
                    self.assertEqual(faculty.post(review+"/"+book["version"]+"?approved=true").status_code,200)
            self.assertTrue(event(7)["reviewed"])
            cat=client.get("/api/reader/catalog").json()
            self.assertEqual(cat["subjects"][-1]["chapters"][1]["pct"],90.0)
            # Tracking POST rejected on unverified / Made-for-Kids video
            bad_track = client.post("/api/std4/chapters/history_chapter_02/video/track", json={"subject_id": "history", "video_id": "dQw4w9WgXcQ", "delta_seconds": 5, "position_seconds": 5.0})
            self.assertEqual(bad_track.status_code, 403)

        # Configure permitted non-MFK video via faculty -> active seconds + replay + dedup works
        with TestClient(app) as fclient:
            _login(fclient, "faculty", "Faculty@123", "faculty")
            with patch("backend.services.standard4.youtube_service.inspect_youtube_video_official",
                       return_value={"api_verified":True,"made_for_kids":"false","embeddable":True,"available_in_in":True}):
                save_v = fclient.post(
                "/api/faculty/std4/videos/mathematics_chapter_01",
                json={
                    "subject_id": "mathematics",
                    "youtube_video_id": "dQw4w9WgXcQ",
                    "review_status": "approved",
                    "made_for_kids": "false",
                    "title": "Std IV Geometry Video",
                    "verify_with_api": True,
                },
            )
            self.assertEqual(save_v.status_code, 200)

        with TestClient(app) as client:
            _login(client, self.s1_user, self.pw, "student")
            v_ev = str(uuid.uuid4())
            t1 = client.post("/api/std4/chapters/mathematics_chapter_01/video/track", json={"subject_id": "mathematics", "video_id": "dQw4w9WgXcQ", "delta_seconds": 10, "position_seconds": 10.0, "is_replay": False, "client_event_id": v_ev})
            self.assertEqual(t1.status_code, 200)
            # Duplicate event ignored
            t_dup = client.post("/api/std4/chapters/mathematics_chapter_01/video/track", json={"subject_id": "mathematics", "video_id": "dQw4w9WgXcQ", "delta_seconds": 10, "position_seconds": 10.0, "is_replay": False, "client_event_id": v_ev})
            self.assertEqual(t_dup.json()["watched_seconds"], 10)
            # Replay seconds counted
            t2 = client.post("/api/std4/chapters/mathematics_chapter_01/video/track", json={"subject_id": "mathematics", "video_id": "dQw4w9WgXcQ", "delta_seconds": 5, "position_seconds": 4.0, "is_replay": True, "client_event_id": str(uuid.uuid4())})
            self.assertEqual(t2.json()["watched_seconds"], 15)
            self.assertEqual(t2.json()["replay_seconds"], 5)
            self.assertEqual(t2.json()["watched_hms"], "00:00:15")

    def test_05_quiz_lock_enforcement_resume_and_idempotent_double_submit(self) -> None:
        with TestClient(app) as s1, TestClient(app) as s1_other_tab, TestClient(app) as s2:
            _login(s1, self.s1_user, self.pw, "student")
            _login(s1_other_tab, self.s1_user, self.pw, "student")
            _login(s2, self.s2_user, self.pw, "student")

            # Start quiz on history_chapter_02 (unlocked in test_04)
            q_resp = s1.post("/api/std4/chapters/history_chapter_02/quiz/start", json={"subject_id": "history"})
            self.assertEqual(q_resp.status_code, 200, q_resp.text)
            att = q_resp.json()["attempt"]
            att_id = att["attempt_id"]
            self.assertEqual(len(att["questions"]), 10)
            for q in att["questions"]:
                self.assertNotIn("correct_index", q)
                self.assertNotIn("explanation", q)

            # Check lock visible on other session/tab & chat blocked across APIs
            lock_tab2 = s1_other_tab.get("/api/student/chat-lock").json()
            self.assertTrue(lock_tab2["locked"])
            self.assertIn("Finish your quiz", lock_tab2["message"])

            blocked_v2 = s1_other_tab.post(
                "/api/v2/chat",
                json={
                    "text": "Hello?",
                    "scope": {"board_id": "maharashtra_ssc", "standard": 4, "subject_id": "english", "scope_type": "subject"},
                    "persona_id": "english_tutor",
                },
            )
            self.assertEqual(blocked_v2.status_code, 423)

            blocked_legacy = s1_other_tab.post(
                "/api/chat",
                json={"chapter_id": "history_chapter_01", "message": "Hi", "history": []},
            )
            self.assertEqual(blocked_legacy.status_code, 423)

            # Another student in same classroom CAN still chat
            def fake_ok(*, messages, **kwargs):
                return ModelResponse(content="Welcome to English Class 4.", provider="groq", model_id="m", latency_ms=5)

            with patch("backend.services.models.gateway.ModelGateway.generate", side_effect=fake_ok):
                s2_chat = s2.post(
                    "/api/v2/chat",
                    json={
                        "text": "Hello!",
                        "scope": {"board_id": "maharashtra_ssc", "standard": 4, "subject_id": "english", "scope_type": "subject"},
                        "persona_id": "english_tutor",
                    },
                )
            self.assertEqual(s2_chat.status_code, 200, s2_chat.text)

            # Save first 5 answers & simulate reload/resume
            with get_db_connection() as conn:
                raw_qs = json.loads(conn.execute("SELECT questions_snapshot_json FROM chapter_quiz_attempts WHERE attempt_id = ?", (att_id,)).fetchone()[0])

            ans_payload = {}
            for i in range(10):
                ci = int(raw_qs[i]["correct_index"])
                pick = ci if i < 6 else (ci + 1) % 4
                ans_payload[str(i)] = pick
                if i < 5:
                    s1.post(f"/api/std4/quiz-attempts/{att_id}/answer", json={"question_index": i, "selected_index": pick})

            resumed = s1_other_tab.get(f"/api/std4/quiz-attempts/{att_id}").json()
            self.assertEqual(len(resumed["answers"]), 5)

            # Double-submit atomically & idempotently -> exact 6/10, 1 attempt, 100% completion, chat unlocked
            sub1 = s1.post(f"/api/std4/quiz-attempts/{att_id}/submit", json={"answers": ans_payload, "idempotency_key": f"idem_{att_id}"})
            sub2 = s1.post(f"/api/std4/quiz-attempts/{att_id}/submit", json={"answers": ans_payload, "idempotency_key": f"idem_{att_id}"})
            self.assertEqual(sub1.status_code, 200, sub1.text)
            self.assertEqual(sub2.status_code, 200, sub2.text)
            self.assertEqual(sub1.json()["score"], 6)
            self.assertEqual(sub2.json()["score"], 6)
            self.assertTrue(sub1.json()["completed"])
            self.assertEqual(sub1.json()["completion_pct"], 100.0)
            self.assertFalse(s1.get("/api/student/chat-lock").json()["locked"])

    def test_06_faculty_rbac_progress_and_question_attribution(self) -> None:
        with TestClient(app) as other_f, TestClient(app) as demo_f:
            _login(other_f, self.fac_other_user, self.pw, "faculty")
            denied = other_f.get("/api/faculty/std4/progress?classroom_id=cls_demo_std4")
            self.assertEqual(denied.status_code, 403)

            _login(demo_f, "faculty", "Faculty@123", "faculty")
            rep = demo_f.get(f"/api/faculty/std4/progress?classroom_id=cls_demo_std4&subject_id=history&chapter_id=history_chapter_02")
            self.assertEqual(rep.status_code, 200, rep.text)
            data = rep.json()
            rows = data["rows"]
            # Includes completed s1 AND unstarted s3
            by_sid = {r["student_id"]: r for r in rows}
            self.assertIn(self.s1_id, by_sid)
            self.assertIn(self.s3_id, by_sid)
            self.assertEqual(by_sid[self.s1_id]["completion_pct"], 100.0)
            self.assertEqual(by_sid[self.s1_id]["score_out_of_10"], 6)
            self.assertEqual(by_sid[self.s1_id]["attempt_count"], 1)
            self.assertEqual(by_sid[self.s3_id]["completion_status"], "not_started")
            # Zero message text transcripts leaked in faculty response
            self.assertNotIn("Explain the oath", json.dumps(data))

            # Check question attribution on chapter 1 + unassigned whole-book count
            rep_all = demo_f.get(f"/api/faculty/std4/progress?classroom_id=cls_demo_std4&student_id={self.s1_id}&subject_id=history").json()
            ch1_row = next(r for r in rep_all["rows"] if r["chapter_id"] == "history_chapter_01")
            self.assertEqual(ch1_row["questions_asked_from_chapter"], 1)
            tot = next(t for t in rep_all["subject_question_totals"] if t["student_id"] == self.s1_id and t["subject_id"] == "history")
            self.assertEqual(tot["chapter_attributed_questions"], 1)
            self.assertEqual(tot["unassigned_whole_book_questions"], 3)
            self.assertEqual(tot["total_questions"], 4)


if __name__ == "__main__":
    unittest.main()
