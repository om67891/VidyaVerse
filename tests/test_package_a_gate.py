"""Package A Gate Tests: Migrations, Dual Auth, CSRF, RBAC, Ownership, Recent-N Ordering."""
from __future__ import annotations

import shutil
import tempfile
import unittest
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from backend.database.connection import init_connection
from backend.database.migrations import apply_pending_migrations, rollback_migration
from backend.main import app
from backend.repositories.conversation_repository import get_conversation_repository


class PackageAGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        apply_pending_migrations()
        cls.created_convs: list[str] = []

    @classmethod
    def tearDownClass(cls) -> None:
        repo = get_conversation_repository()
        for cid in cls.created_convs:
            try:
                repo.delete_conversation(cid)
            except Exception:
                pass

    def test_01_reversible_migration_on_temp_db(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "test_mig.db"
            shutil.copy2("data/backups/pre_product_build_20261208/vidyaverse.db", db_file)
            applied = apply_pending_migrations(db_file)
            self.assertIn("001_product_foundation", applied)

            conn = init_connection(db_file)
            try:
                cnt = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
                self.assertEqual(cnt, 4)
                ucnt = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                self.assertGreaterEqual(ucnt, 5)
            finally:
                conn.close()

            rolled = rollback_migration(0, db_file)
            self.assertIn("001_product_foundation", rolled)
            reapplied = apply_pending_migrations(db_file)
            self.assertIn("001_product_foundation", reapplied)

    def test_02_unauthenticated_blocked(self) -> None:
        client = TestClient(app)
        for method, path in [
            ("GET", "/api/conversations"),
            ("GET", "/api/faculty/uploads"),
            ("GET", "/api/dev/diagnostics"),
            ("POST", "/api/llm/provider"),
            ("GET", "/api/v2/conversations"),
        ]:
            resp = client.request(method, path, json={"provider": "ollama"} if method == "POST" else None)
            self.assertEqual(resp.status_code, 401, f"Expected 401 for {method} {path}, got {resp.status_code}")

    def test_03_dual_logins_csrf_and_role_isolation(self) -> None:
        s1_client = TestClient(app)
        # Student cannot log into faculty portal
        bad_portal = s1_client.post(
            "/api/auth/login",
            json={"username": "student1", "password": "Student@123", "portal": "faculty"},
        )
        self.assertEqual(bad_portal.status_code, 403)

        # Student1 valid login
        ok_s1 = s1_client.post(
            "/api/auth/login",
            json={"username": "student1", "password": "Student@123", "portal": "student"},
        )
        self.assertEqual(ok_s1.status_code, 200)
        s1_data = ok_s1.json()
        self.assertTrue(s1_data["authenticated"])
        self.assertEqual(s1_data["user"]["role"], "student")
        s1_csrf = s1_data["csrf_token"]

        # CSRF enforced on cookie POST
        no_csrf = s1_client.post(
            "/api/conversations",
            json={"subject_id": "mathematics", "chat_scope": "subject", "persona_id": "maths_guide"},
        )
        self.assertEqual(no_csrf.status_code, 403)

        # Student forbidden from faculty/admin routes
        self.assertEqual(s1_client.get("/api/faculty/uploads").status_code, 403)
        self.assertEqual(s1_client.get("/api/dev/diagnostics").status_code, 403)
        self.assertEqual(
            s1_client.post(
                "/api/llm/provider",
                json={"provider": "ollama"},
                headers={"X-CSRF-Token": s1_csrf},
            ).status_code,
            403,
        )

        # Student1 creates subject & chapter conversations
        c_sub = s1_client.post(
            "/api/conversations",
            json={"subject_id": "mathematics", "chat_scope": "subject", "persona_id": "maths_guide", "title": "Gate Test Subject"},
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(c_sub.status_code, 200)
        conv_sub_id = c_sub.json()["conversation_id"]
        self.created_convs.append(conv_sub_id)
        self.assertIsNone(c_sub.json()["chapter_id"])
        self.assertEqual(c_sub.json()["chat_scope"], "subject")

        c_chap = s1_client.post(
            "/api/conversations",
            json={
                "subject_id": "mathematics",
                "chat_scope": "chapter",
                "chapter_id": "mathematics_chapter_02",
                "persona_id": "maths_guide",
                "title": "Gate Test Chapter",
            },
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(c_chap.status_code, 200)
        conv_chap_id = c_chap.json()["conversation_id"]
        self.created_convs.append(conv_chap_id)
        self.assertEqual(c_chap.json()["chapter_id"], "mathematics_chapter_02")

        # Student1 can rename own conversation
        ren = s1_client.patch(
            f"/api/conversations/{conv_sub_id}",
            json={"title": "Renamed Subject Chat"},
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(ren.status_code, 200)

        # Student2 logs in and CANNOT read/rename/delete Student1's conversation
        s2_client = TestClient(app)
        ok_s2 = s2_client.post(
            "/api/auth/login",
            json={"username": "student2", "password": "Student@123", "portal": "student"},
        )
        self.assertEqual(ok_s2.status_code, 200)
        s2_csrf = ok_s2.json()["csrf_token"]

        self.assertEqual(s2_client.get(f"/api/conversations/{conv_sub_id}").status_code, 403)
        self.assertEqual(
            s2_client.delete(
                f"/api/conversations/{conv_sub_id}",
                headers={"X-CSRF-Token": s2_csrf},
            ).status_code,
            403,
        )

        # Faculty1 login works on faculty portal, not student portal; cannot read dev diagnostics (admin only)
        f1_client = TestClient(app)
        self.assertEqual(
            f1_client.post("/api/auth/login", json={"username": "faculty1", "password": "Faculty@123", "portal": "student"}).status_code,
            403,
        )
        ok_f1 = f1_client.post("/api/auth/login", json={"username": "faculty1", "password": "Faculty@123", "portal": "faculty"})
        self.assertEqual(ok_f1.status_code, 200)
        self.assertEqual(f1_client.get("/api/faculty/uploads").status_code, 200)
        self.assertEqual(f1_client.get("/api/dev/diagnostics").status_code, 403)
        # Faculty1 has cls_std10_a assigned, NOT cls_std10_b
        cls_list = f1_client.get("/api/auth/my-classrooms").json()["classrooms"]
        cls_ids = [c["classroom_id"] for c in cls_list]
        self.assertIn("cls_std10_a", cls_ids)
        self.assertNotIn("cls_std10_b", cls_ids)

    def test_04_recent_messages_ordering_and_idempotency(self) -> None:
        repo = get_conversation_repository()
        conv = repo.create_conversation(
            subject_id="history",
            chat_scope="subject",
            persona_id="shivaji_maharaj",
            user_id="usr_student1",
        )
        cid = conv["conversation_id"]
        self.created_convs.append(cid)

        for i in range(1, 8):
            repo.add_message(
                conversation_id=cid,
                role="user" if i % 2 == 1 else "assistant",
                content=f"Turn message {i}",
                client_message_id=f"cm_{cid}_{i}",
            )
        # Re-send duplicate idempotency key
        repo.add_message(
            conversation_id=cid,
            role="user",
            content="Turn message 7 DUPLICATE SHOULD IGNORE",
            client_message_id=f"cm_{cid}_7",
        )

        all_msgs = repo.get_messages(cid)
        self.assertEqual(len(all_msgs), 7)

        recent4 = repo.get_recent_messages(cid, limit=4)
        self.assertEqual([m["content"] for m in recent4], [
            "Turn message 4",
            "Turn message 5",
            "Turn message 6",
            "Turn message 7",
        ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
