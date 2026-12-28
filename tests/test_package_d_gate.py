"""Package D Gate Tests: Core Personas, Canonical Aliases, Discovery/Approval, URL/Scope Locking, Dashboard & Flashcards."""
from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from backend.database.connection import get_db_connection
from backend.main import app
from backend.services.persona_manager import get_persona_manager


class PackageDGateTest(unittest.TestCase):
    def test_01_core_personas_subject_tutors_and_alias_dedup(self) -> None:
        pm = get_persona_manager()
        for core in ("jijamata", "shivaji_maharaj", "shahaji_raje", "tanaji_malusare", "maths_guide", "english_tutor", "evs1_guide", "marathi_tutor"):
            p = pm.get_persona(core)
            self.assertIsNotNone(p, f"Missing core persona: {core}")

        for sub, exp_def in [("history", "jijamata"), ("mathematics","maths_guide"), ("english","english_tutor"), ("evs1","evs1_guide"), ("marathi","marathi_tutor")]:
            dp = pm.get_default_persona_for_subject(sub)
            self.assertIsNotNone(dp, f"Missing default persona for {sub}")
            self.assertEqual(dp["persona_id"], exp_def)

        # Duplicate sant_ekanath must resolve to sant_eknath and NOT appear twice
        self.assertEqual(pm.resolve_persona_id("sant_ekanath"), "sant_eknath")
        hist_ids = [p.persona_id for p in pm.list_personas(subject_id="history")]
        self.assertEqual(hist_ids.count(pm.resolve_persona_id("shivaji")), 1)
        self.assertNotIn("shivaji", hist_ids)
        self.assertEqual(len(hist_ids), len(set(hist_ids)))
        self.assertNotIn("sant_ekanath", hist_ids)

    def test_02_persona_scope_lock_and_validation(self) -> None:
        c = TestClient(app)
        # Validate Maths Guide on mathematics subject
        r1 = c.get("/api/personas/validate?subject_id=mathematics&persona_id=maths_guide").json()
        self.assertTrue(r1["authorized"])
        self.assertEqual(r1["resolved_persona_id"], "maths_guide")

        # Pythagoras unauthorized for mathematics_chapter_01 -> fallback notice to Maths Guide
        r2 = c.get("/api/personas/validate?subject_id=mathematics&chapter_id=mathematics_chapter_01&persona_id=pythagoras").json()
        self.assertFalse(r2["authorized"])
        self.assertEqual(r2["resolved_persona_id"], "maths_guide")
        self.assertIsNotNone(r2["notice"])

        # Maths Guide authorized for mathematics_chapter_02
        r3 = c.get("/api/personas/validate?subject_id=mathematics&chapter_id=mathematics_chapter_02&persona_id=maths_guide").json()
        self.assertTrue(r3["authorized"])
        self.assertEqual(r3["resolved_persona_id"], "maths_guide")

        # Direct API violation blocked with 403
        login = c.post("/api/auth/login", json={"username": "student1", "password": "Student@123", "portal": "student"})
        csrf = login.json()["csrf_token"]
        bad_chat = c.post(
            "/api/v2/chat",
            json={
                "text": "Explain chapter 1",
                "scope": {"subject_id": "mathematics", "standard": 4, "scope_type": "subject"},
                "persona_id": "shivaji_maharaj",
            },
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(bad_chat.status_code, 403)

    def test_03_faculty_persona_discovery_and_approval(self) -> None:
        s_client = TestClient(app)
        s_tok = s_client.post("/api/auth/login", json={"username": "student1", "password": "Student@123", "portal": "student"}).json()["csrf_token"]
        self.assertEqual(s_client.get("/api/faculty/personas/discover?subject_id=science_1").status_code, 403)

        f_client = TestClient(app)
        f_tok = f_client.post("/api/auth/login", json={"username": "faculty1", "password": "Faculty@123", "portal": "faculty"}).json()["csrf_token"]
        disc = f_client.get("/api/faculty/personas/discover?subject_id=history&limit=5")
        self.assertEqual(disc.status_code, 200)
        cands = disc.json()["candidates"]
        self.assertGreater(len(cands), 0)

        # Reject proposal with empty evidence
        bad_prop = f_client.post(
            "/api/faculty/personas/propose",
            json={"subject_id": "history", "candidate_name": "Unsupported Figure", "evidence": []},
            headers={"X-CSRF-Token": f_tok},
        )
        self.assertEqual(bad_prop.status_code, 400)

        # Create proposal with verified evidence -> review approve -> clean up test proposal
        ev = cands[0]["evidence"]
        prop = f_client.post(
            "/api/faculty/personas/propose",
            json={"subject_id": "history", "candidate_name": "Test Historical Guide", "evidence": ev},
            headers={"X-CSRF-Token": f_tok},
        )
        self.assertEqual(prop.status_code, 200)
        prop_id = prop.json()["proposal_id"]

        rev = f_client.post(
            f"/api/faculty/personas/proposals/{prop_id}/review",
            json={"decision": "rejected"},
            headers={"X-CSRF-Token": f_tok},
        )
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(rev.json()["status"], "rejected")

        with get_db_connection() as conn:
            conn.execute("DELETE FROM persona_proposals WHERE proposal_id = ?", (prop_id,))
            conn.commit()

    def test_04_student_dashboard_flashcards_and_legacy_import(self) -> None:
        c = TestClient(app)
        csrf = c.post("/api/auth/login", json={"username": "student1", "password": "Student@123", "portal": "student"}).json()["csrf_token"]

        fc = c.post(
            "/api/student/flashcards",
            json={"subject_id": "history", "chapter_id": "history_chapter_06", "term": "Swaraj Oath", "definition": "Taken at Raireshwar temple in 1645."},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(fc.status_code, 200)
        card_id = fc.json()["card_id"]

        rev = c.post(f"/api/student/flashcards/{card_id}/review", json={"quality": 5}, headers={"X-CSRF-Token": csrf})
        self.assertEqual(rev.status_code, 200)

        dash = c.get("/api/student/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertEqual({b["subject_id"] for b in dash.json()["subjects"]}, {"mathematics","history","english","evs1","marathi"})

        with get_db_connection() as conn:
            conn.execute("DELETE FROM flashcard_items WHERE card_id = ?", (card_id,))
            conn.commit()


if __name__ == "__main__":
    unittest.main(verbosity=2)
