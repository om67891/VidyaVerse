"""Final Product Consolidation, Groq Gateway, Prototype Auth & History Persistence Gate Tests."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.database.migrations import apply_pending_migrations
from backend.main import app
from backend.services.history_service import _SESSIONS
from backend.services.models.gateway import ModelGatewayError, get_model_gateway


class _MockJsonResponse:
    def __init__(self, status_code: int, payload: dict, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self) -> dict:
        return self._payload


class FinalConsolidationGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        apply_pending_migrations()
        cls.created_history_ids: list[str] = []

    @classmethod
    def tearDownClass(cls) -> None:
        if cls.created_history_ids:
            with get_db_connection() as conn:
                placeholders = ",".join("?" for _ in cls.created_history_ids)
                conn.execute(f"DELETE FROM messages WHERE conversation_id IN ({placeholders})", cls.created_history_ids)
                conn.execute(f"DELETE FROM conversations WHERE conversation_id IN ({placeholders})", cls.created_history_ids)
                conn.commit()

    def test_01_groq_gateway_and_cloudflare_url_normalization(self) -> None:
        gw = get_model_gateway()
        orig_url = settings.cloudflare_base_url
        orig_model = settings.groq_model
        orig_groq = settings.groq_api_key
        orig_offline = settings.offline_strict_mode
        try:
            settings.cloudflare_base_url = "https://cloudflare.com"
            cf_base = gw._cloudflare_openai_base("acc123")
            self.assertEqual(cf_base, "https://api.cloudflare.com/client/v4/accounts/acc123/ai/v1")

            # Missing Groq key yields clean GROQ_NOT_CONFIGURED (never secret leak or crash)
            settings.groq_api_key = ""
            settings.offline_strict_mode = False
            with self.assertRaises(ModelGatewayError) as ctx:
                gw.generate([{"role": "user", "content": "hi"}], role="tutor", provider="groq")
            self.assertEqual(ctx.exception.code, "GROQ_NOT_CONFIGURED")

            # Mocked valid Groq call returns NormalizedModelResponse
            settings.groq_model = "test-model"
            settings.groq_api_key = "mock-credential"

            class _FakeClient:
                def __init__(self, *a, **kw): pass
                def __enter__(self): return self
                def __exit__(self, *a): return False
                def post(self, *a, **kw):
                    return _MockJsonResponse(
                        200,
                        {"choices": [{"finish_reason":"stop","message": {"content": "Swaraj was established by Shivaji Maharaj."}}],
                         "usage": {"prompt_tokens": 12, "completion_tokens": 8}},
                    )

            with patch("backend.services.models.gateway.httpx.Client", _FakeClient):
                resp = gw.generate([{"role": "user", "content": "Explain Swaraj"}], role="tutor", provider="groq")
            self.assertEqual(resp.provider, "groq")
            self.assertEqual(resp.model_id, settings.groq_model)
            self.assertIn("Swaraj", resp.content)
        finally:
            settings.cloudflare_base_url = orig_url
            settings.groq_api_key = orig_groq
            settings.groq_model = orig_model
            settings.offline_strict_mode = orig_offline

    def test_02_prototype_demo_auth_and_seed_visibility(self) -> None:
        client = TestClient(app)
        cfg = client.get("/api/auth/demo-config")
        self.assertEqual(cfg.status_code, 200)
        cfg_data = cfg.json()
        self.assertTrue(cfg_data["demo_mode"])

        # Student demo login
        s_client = TestClient(app)
        s_res = s_client.post("/api/auth/login", json={"username": "student", "password": "Student@123", "portal": "student"})
        self.assertEqual(s_res.status_code, 200)
        self.assertEqual(s_res.json()["user"]["username"], "student")
        self.assertEqual(s_res.json()["user"]["role"], "student")

        # Student sees seeded demo dashboard data & cannot open faculty portal API
        dash = s_client.get("/api/student/dashboard")
        self.assertEqual(dash.status_code, 200)
        titles = [a["title"] for a in dash.json().get("assigned_assessments", [])]
        self.assertTrue(any("Swaraj" in t for t in titles))
        self.assertFalse(any("Pythagoras" in a["body"] for a in dash.json()["announcements"]))
        self.assertFalse(any("Pythagoras" in t for t in titles))  # Grade 10 seed is hidden from Std 4
        self.assertEqual(s_client.get("/api/faculty/assessments").status_code, 403)

        # Faculty demo login
        f_client = TestClient(app)
        f_res = f_client.post("/api/auth/login", json={"username": "faculty", "password": "Faculty@123", "portal": "faculty"})
        self.assertEqual(f_res.status_code, 200)
        self.assertEqual(f_res.json()["user"]["username"], "faculty")
        self.assertEqual(f_res.json()["user"]["role"], "faculty")
        fov = f_client.get("/api/faculty/assessments")
        self.assertEqual(fov.status_code, 200)
        a_titles = [a["title"] for a in fov.json().get("assessments", [])]
        self.assertTrue(any("Demo" in t for t in a_titles))

    def test_03_legacy_chat_and_history_sqlite_persistence_across_restart(self) -> None:
        s_client = TestClient(app)
        s_res = s_client.post("/api/auth/login", json={"username": "student", "password": "Student@123", "portal": "student"})
        self.assertEqual(s_res.status_code, 200)
        csrf = s_res.json()["csrf_token"]

        # Legacy /api/chat delegates cleanly to UnifiedOrchestrator (sympy tool works offline without LLM!)
        chat_res = s_client.post(
            "/api/chat",
            json={"chapter_id": "mathematics", "message": "Solve 3*x + 5 = 20", "subject_id": "mathematics", "history": []},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(chat_res.status_code, 200)
        self.assertIn("5", chat_res.json()["answer"])

        # History start -> persists in SQLite & restores even after clearing _SESSIONS memory cache
        h_start = s_client.get("/api/history/session/start")
        self.assertEqual(h_start.status_code, 200)
        sid = h_start.json()["session_id"]
        self.created_history_ids.append(sid)

        h_action = s_client.post(
            "/api/history/action",
            json={"session_id": sid, "action_type": "select_lesson", "lesson_id": "HIST_L04"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(h_action.status_code, 200)
        self.assertEqual(h_action.json()["current_lesson_id"], "HIST_L04")

        # Simulate process restart by clearing _SESSIONS RAM cache
        _SESSIONS.clear()
        h_reloaded = s_client.get(f"/api/history/session/start?session_id={sid}")
        self.assertEqual(h_reloaded.status_code, 200)
        self.assertEqual(h_reloaded.json()["current_lesson_id"], "HIST_L04")
        self.assertGreaterEqual(len(h_reloaded.json()["messages"]), 1)

    def test_04_retrieval_failure_reported_honestly_and_bounded_regen(self) -> None:
        from backend.services.knowledge.hybrid_retriever import HybridRetriever
        from backend.services.orchestrator import _validate_response_quality, get_orchestrator
        from backend.schemas_v2 import CanonicalChatRequest, ScopeSpec, UserProfile

        # Verify retrieval_error is surfaced explicitly when vector store throws & FTS hits nothing
        hr = HybridRetriever()
        with patch("backend.services.retrieval_service.embed_query_e5", side_effect=OSError("Simulated paging file error")):
            res = hr.retrieve(query="xyznonexistenttoken999", subject_id="history", chapter_id="history_chapter_06", top_k=3)
        self.assertTrue(res["retrieval_degraded"])
        self.assertIn("OSError", res["vector_error"])
        self.assertIsNotNone(res["retrieval_error"])

        # Verify orchestrator returns explicit RETRIEVAL_ERROR instead of misleading 'insufficient_evidence'
        s_user = UserProfile(user_id="usr_demo_student", username="student", display_name="Demo Student", role="student", school_id="school_default", standard=4, board_id="maharashtra_ssc")
        with patch("backend.services.retrieval_service.embed_query_e5", side_effect=OSError("Simulated paging file error")):
            resp = get_orchestrator().process_turn(
                CanonicalChatRequest(
                    text="xyznonexistenttoken999",
                    scope=ScopeSpec(board_id="maharashtra_ssc", standard=4, subject_id="history", chapter_id="history_chapter_06", scope_type="chapter"),
                    persona_id="shivaji_maharaj",
                ),
                s_user,
            )
        self.assertEqual(resp.error_code, "RETRIEVAL_ERROR")
        self.assertEqual(resp.mode, "error")

        # Verify quality validator detects broken roleplay & language mismatch
        self.assertIsNotNone(_validate_response_quality("As an AI assistant I do not have children.", "en", True, False, "curriculum_qa"))
        self.assertIsNotNone(_validate_response_quality("This answer is in English only.", "mr", False, False, "curriculum_qa"))
        self.assertIsNone(_validate_response_quality("मी शिवाजी भोसले, रयतेच्या स्वराज्यासाठी लढलो.", "mr", True, False, "curriculum_qa"))

        from backend.services.tools.math_solver import solve_math_query
        hyp_res = solve_math_query("Draw 45-degree and 90-degree angles and find hypotenuse if legs are 6 cm and 8 cm.")
        self.assertIsNotNone(hyp_res)
        self.assertEqual(hyp_res["result"], "10")

        # Verify Groq-only mode blocks switching to Ollama/Gemini/Cloudflare and refuses silent fallback
        from backend.services.llm_provider import get_active_provider, set_active_provider
        self.assertEqual(get_active_provider(), "groq")
        with self.assertRaises(ValueError):
            set_active_provider("ollama")
        with self.assertRaises(ValueError):
            set_active_provider("gemini")

        # Verify 30% demo quota reserve & /api/llm/usage monitoring endpoint cleanly
        gw = get_model_gateway()
        usage = gw.get_usage_summary()
        self.assertEqual(usage["demo_reserve_pct"], 30.0)
        self.assertEqual(usage["automated_token_ceiling"], int(usage["daily_token_budget"] * 0.7))

        # Automated call pauses at 70% threshold (DEMO_QUOTA_RESERVED), while is_demo_manual=True still succeeds below 100%
        with patch("backend.services.models.gateway.settings.groq_daily_token_budget", 1000):
            with patch("backend.services.models.gateway.get_db_connection") as mock_db:
                mock_conn = mock_db.return_value.__enter__.return_value
                mock_conn.execute.return_value.fetchone.return_value = (750,)
                with self.assertRaises(ModelGatewayError) as q_err:
                    gw._check_daily_budget("groq", is_demo_manual=False)
                self.assertEqual(q_err.exception.code, "DEMO_QUOTA_RESERVED")
                # Manual demo session proceeds seamlessly within reserved 30%
                gw._check_daily_budget("groq", is_demo_manual=True)

        client = TestClient(app)
        login = client.post("/api/auth/login", json={"username": "student", "password": "Student@123", "portal": "student"})
        self.assertEqual(login.status_code, 200)
        u_res = client.get("/api/llm/usage")
        self.assertEqual(u_res.status_code, 200)
        self.assertEqual(u_res.json()["provider"], "groq")
        self.assertEqual(u_res.json()["demo_reserve_pct"], 30.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
