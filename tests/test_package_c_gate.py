"""Package C Gate Tests: Groq adapter, thinking isolation, offline mode guard, TaskPlan resolution, SymPy/visual integration, streaming."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app
from backend.schemas_v2 import ScopeSpec
from backend.services.models.gateway import ModelGatewayError, get_model_gateway, strip_reasoning_artifacts
from backend.services.models.planner import build_task_plan
from backend.services.tools.math_solver import solve_math_query


class _FakeResponse:
    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self._body = body
        self.text = json.dumps(body)

    def json(self) -> dict:
        return self._body


class PackageCGateTest(unittest.TestCase):
    def test_01_strip_thinking_and_offline_strict_mode(self) -> None:
        raw = "<think>Secret chain of thought</think>\nShivaji Maharaj captured Torna Fort in 1646."
        self.assertEqual(strip_reasoning_artifacts(raw), "Shivaji Maharaj captured Torna Fort in 1646.")

        gw = get_model_gateway()
        orig_strict = settings.offline_strict_mode
        try:
            settings.offline_strict_mode = True
            with patch("httpx.Client.post") as post:
                with self.assertRaises(ModelGatewayError):
                    gw.generate([{"role":"user","content":"Hello"}])
                post.assert_not_called()
        finally:
            settings.offline_strict_mode = orig_strict

    def test_02_groq_adapter_normalized_and_error_states(self) -> None:
        gw = get_model_gateway()
        orig_key = settings.groq_model
        orig_gkey = settings.groq_api_key
        try:
            # 1. Missing key -> clean typed error
            settings.groq_model = ""
            settings.groq_api_key = ""
            with self.assertRaises(ModelGatewayError) as ctx:
                gw.generate([{"role": "user", "content": "Hello"}], provider="groq")
            self.assertEqual(ctx.exception.code, "GROQ_NOT_CONFIGURED")

            # 2. Valid Groq response with mocked httpx
            settings.groq_model = "test-model"
            settings.groq_api_key = "xai-test-secret-do-not-leak-99999"

            class _FakeClient:
                def __init__(self, *a, **kw):
                    pass
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    return False
                def post(self, url, headers=None, json=None):
                    return _FakeResponse(
                        200,
                        {
                            "model": "test-model",
                            "choices": [{"finish_reason": "stop", "message": {"content": "<think>hidden</think>Hello from Groq tutor!"}}],
                            "usage": {"prompt_tokens": 18, "completion_tokens": 6},
                        },
                    )

            with patch("backend.services.models.gateway.httpx.Client", _FakeClient):
                res = gw.generate([{"role": "user", "content": "Hi"}], provider="groq")
            self.assertEqual(res.provider, "groq")
            self.assertEqual(res.content, "Hello from Groq tutor!")
            self.assertEqual(res.tokens_in, 18)

            # 3. Invalid auth -> redacted error without secret value
            class _Fake401Client(_FakeClient):
                def post(self, url, headers=None, json=None):
                    return _FakeResponse(401, {"error": "Bad token xai-test-secret-do-not-leak-99999"})

            with patch("backend.services.models.gateway.httpx.Client", _Fake401Client):
                with self.assertRaises(ModelGatewayError) as err401:
                    gw.generate([{"role": "user", "content": "Hi"}], provider="groq")
                self.assertEqual(err401.exception.code, "AUTH_INVALID")
                self.assertNotIn("xai-test-secret", str(err401.exception))
        finally:
            settings.groq_model = orig_key
            settings.groq_api_key = orig_gkey
            # Reset circuit breaker cleanly for subsequent tests
            gw._cb._failures.clear()
            gw._cb._opened_at.clear()

    def test_03_task_planner_and_sympy_tools(self) -> None:
        scope_hist = ScopeSpec(subject_id="history", standard=4, scope_type="subject")
        plan_greet, _ = build_task_plan("Hi, who are you?", scope_hist, [], "jijamata", "Rajmata Jijabai")
        self.assertEqual(plan_greet.intent, "greeting")
        self.assertFalse(plan_greet.needs_rag)

        recent = [
            {"role": "user", "content": "Main topics of Saints chapter?"},
            {"role": "assistant", "content": "1. Sant Namdeo — Bhakti across Maharashtra\n2. Sant Dnyaneshwar — Dnyaneshwari in Marathi\n3. Sant Tukaram — Abhangas"},
        ]
        plan_ord, standalone = build_task_plan("Explain the second one", scope_hist, recent, "jijamata", "Rajmata Jijabai")
        self.assertIn("Dnyaneshwar", standalone)

        # Math solver checks M02, M04, M08, M09, M10, M11
        self.assertEqual(solve_math_query("Similar triangles sides 4 cm and 6 cm scale factor small to large")["result"], "1.5")
        self.assertEqual(solve_math_query("Hypotenuse 13 cm and leg 5 cm, other leg?")["result"], "12")
        self.assertEqual(solve_math_query("Distance between A(1,2) and B(4,6)")["result"], "5")
        self.assertEqual(solve_math_query("What is sin 30 degrees?")["result"], "1/2")
        self.assertEqual(solve_math_query("Cylinder radius 3 cm, height 7 cm, pi=22/7")["result"], "198")
        self.assertIn("0.75 (75%)", solve_math_query("Show 3/4 as decimal and percent and 7 x 8")["result"])

    def test_04_v2_chat_and_graceful_outage_fallback(self) -> None:
        c = TestClient(app)
        login = c.post("/api/auth/login", json={"username": "student1", "password": "Student@123", "portal": "student"})
        self.assertEqual(login.status_code, 200)
        csrf = login.json()["csrf_token"]

        # Simulate upstream outage during math solve -> SymPy still provides verified result + graceful partial status!
        with patch.object(get_model_gateway(), "generate", side_effect=ModelGatewayError("TIMEOUT", "Simulated timeout", "groq")):
            resp = c.post(
                "/api/v2/chat",
                json={
                    "text": "Hypotenuse is 13 cm and leg is 5 cm, find other leg and draw triangle",
                    "scope": {"subject_id": "mathematics", "board_id": "maharashtra_ssc", "standard": 4, "scope_type": "subject"},
                    "persona_id": "maths_guide",
                },
                headers={"X-CSRF-Token": csrf},
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["mode"], "verified_math")
        self.assertEqual(body["model_provider"],"local")
        self.assertEqual(body["status"], "completed")
        self.assertEqual(body["speaker_persona_id"], "maths_guide")
        btypes = [b["type"] for b in body["blocks"]]
        self.assertIn("math_steps", btypes)
        self.assertIn("svg_diagram", btypes)
        text_out = body["blocks"][0]["payload"]["markdown"]
        self.assertIn("12", text_out)

        # Clean up test conversation
        c.delete(f"/api/v2/conversations/{body['conversation_id']}", headers={"X-CSRF-Token": csrf})


if __name__ == "__main__":
    unittest.main(verbosity=2)
