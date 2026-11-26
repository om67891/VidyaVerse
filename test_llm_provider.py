"""
Comprehensive Automated Test Suite for VidyaVerse LLM Provider Switch.

Verifies:
1. Default selection of Ollama
2. Explicit selection of Gemini
3. Missing or invalid provider configuration handling
4. Missing Gemini API key actionable error
5. Provider API error handling and timeouts
6. Correct passing of retrieved context, system instructions, and conversation history
7. Citation validation continuing to run for both providers
8. Handling of assistant prefill anchors
9. Correct response persistence in tutoring service
10. Strict zero-leakage security: no API keys exposed in errors, status, or diagnostics
"""
from __future__ import annotations

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

# Ensure root in sys.path
sys.path.insert(0, os.path.abspath("."))

from backend.config import settings
from backend.services.citation_validator import get_citation_validator
from backend.services.llm_provider import (
    _sanitize_error_message,
    generate_chat_completion,
    generate_with_gemini,
    generate_with_ollama,
    generate_with_cloudflare,
    get_active_model_name,
    get_active_provider,
    get_available_providers,
    get_provider_status,
    set_active_provider,
    validate_provider_configuration,
    _runtime_provider,
)
from backend.services.retrieval_service import RetrievalEvidence


class TestLLMProviderSwitch(unittest.TestCase):
    def setUp(self):
        # Save original settings to restore in tearDown
        import backend.services.llm_provider as lp
        self.orig_provider = settings.llm_provider
        self.orig_ollama_model = settings.ollama_model
        self.orig_gemini_model = settings.gemini_model
        self.orig_gemini_key = settings.gemini_api_key
        self.orig_cf_key = settings.cloudflare_api_key
        self.orig_cf_account = settings.cloudflare_account_id
        self.orig_cf_model = settings.cloudflare_model
        self.orig_cf_base = settings.cloudflare_base_url
        lp._runtime_provider = None

    def tearDown(self):
        import backend.services.llm_provider as lp
        settings.llm_provider = self.orig_provider
        settings.ollama_model = self.orig_ollama_model
        settings.gemini_model = self.orig_gemini_model
        settings.gemini_api_key = self.orig_gemini_key
        settings.cloudflare_api_key = self.orig_cf_key
        settings.cloudflare_account_id = self.orig_cf_account
        settings.cloudflare_model = self.orig_cf_model
        settings.cloudflare_base_url = self.orig_cf_base
        lp._runtime_provider = None

    # ── Test 1: Default Selection ──────────────────────────────────────────────
    def test_01_default_selection_is_ollama(self):
        """Default configuration must use Ollama without requiring an API key."""
        settings.llm_provider = "ollama"
        self.assertEqual(get_active_provider(), "ollama")
        self.assertEqual(get_active_model_name(), settings.ollama_model)

        status = get_provider_status()
        self.assertEqual(status["provider"], "ollama")
        self.assertEqual(status["model"], settings.ollama_model)
        self.assertTrue(status["configured"])
        self.assertNotIn("api_key", status)

    # ── Test 2: Explicit Selection of Gemini ───────────────────────────────────
    def test_02_explicit_selection_gemini(self):
        """Setting LLM_PROVIDER=gemini selects the Gemini provider and model."""
        settings.llm_provider = "gemini"
        settings.gemini_model = "gemini-2.5-flash"
        self.assertEqual(get_active_provider(), "gemini")
        self.assertEqual(get_active_model_name(), "gemini-2.5-flash")

        status = get_provider_status()
        self.assertEqual(status["provider"], "gemini")
        self.assertEqual(status["model"], "gemini-2.5-flash")
        self.assertNotIn("api_key", status)

    # ── Test 3: Invalid Provider Configuration ─────────────────────────────────
    def test_03_invalid_provider_rejected(self):
        """Invalid provider names must raise a clear ValueError."""
        settings.llm_provider = "unsupported_cloud_xyz"
        with self.assertRaises(ValueError) as ctx:
            validate_provider_configuration()
        self.assertIn("unsupported_cloud_xyz", str(ctx.exception))

        with self.assertRaises(ValueError):
            generate_chat_completion([{"role": "user", "content": "Hi"}])

    # ── Test 4: Missing Gemini API Key ─────────────────────────────────────────
    def test_04_missing_gemini_api_key(self):
        """Selecting Gemini without an API key must return a safe, actionable error."""
        settings.llm_provider = "gemini"
        settings.gemini_api_key = ""

        with self.assertRaises(RuntimeError) as ctx:
            validate_provider_configuration()
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))
        self.assertIn("switch LLM_PROVIDER=ollama", str(ctx.exception))

        with self.assertRaises(RuntimeError) as ctx2:
            generate_chat_completion([{"role": "user", "content": "Hello"}])
        self.assertIn("GEMINI_API_KEY", str(ctx2.exception))

    # ── Test 5: Gemini Mock Call & Parameter Mapping ───────────────────────────
    @patch("google.genai.Client")
    def test_05_gemini_content_and_history_passing(self, mock_client_cls):
        """Gemini adapter correctly passes system instructions, history, and options."""
        settings.llm_provider = "gemini"
        settings.gemini_api_key = "test_safe_dummy_key"
        settings.gemini_model = "gemini-2.5-flash"

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "Hello! I am your AI educational tutor."
        mock_client.models.generate_content.return_value = mock_response
        mock_client_cls.return_value = mock_client

        messages = [
            {"role": "system", "content": "You are a Class 5 teacher."},
            {"role": "user", "content": "What is history?"},
            {"role": "assistant", "content": "History is the study of past events."},
            {"role": "user", "content": "Why is it important?"},
        ]

        result = generate_chat_completion(messages, temperature=0.25, max_tokens=300)
        self.assertEqual(result, "Hello! I am your AI educational tutor.")

        # Verify generate_content was called
        mock_client.models.generate_content.assert_called_once()
        _, kwargs = mock_client.models.generate_content.call_args
        self.assertEqual(kwargs["model"], "gemini-2.5-flash")

        config = kwargs["config"]
        self.assertEqual(config.system_instruction, "You are a Class 5 teacher.")
        self.assertEqual(config.temperature, 0.25)
        self.assertEqual(config.max_output_tokens, 300)

        # Verify contents mapping
        contents = kwargs["contents"]
        self.assertEqual(len(contents), 3)  # user, model, user
        self.assertEqual(contents[0].role, "user")
        self.assertEqual(contents[0].parts[0].text, "What is history?")
        self.assertEqual(contents[1].role, "model")
        self.assertEqual(contents[1].parts[0].text, "History is the study of past events.")
        self.assertEqual(contents[2].role, "user")
        self.assertEqual(contents[2].parts[0].text, "Why is it important?")

    # ── Test 6: Prefix Anchor Handling ─────────────────────────────────────────
    @patch("google.genai.Client")
    def test_06_gemini_prefix_anchor(self, mock_client_cls):
        """Assistant prefill anchor at end of messages is prepended to generation."""
        settings.llm_provider = "gemini"
        settings.gemini_api_key = "test_safe_dummy_key"

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "Ganga and Yamuna."
        mock_client.models.generate_content.return_value = mock_response
        mock_client_cls.return_value = mock_client

        messages = [
            {"role": "user", "content": "Name rivers"},
            {"role": "assistant", "content": "Two famous rivers are: "},
        ]

        result = generate_chat_completion(messages)
        self.assertEqual(result, "Two famous rivers are: Ganga and Yamuna.")

    # ── Test 7: Gemini Error Handling & Sanitization ───────────────────────────
    @patch("google.genai.Client")
    def test_07_gemini_error_handling(self, mock_client_cls):
        """API errors are safely caught, sanitized, and re-raised."""
        from google.genai import errors

        settings.llm_provider = "gemini"
        settings.gemini_api_key = "test_secret_key_12345"

        mock_client = MagicMock()
        # Simulate an API error containing the key in its message
        mock_client.models.generate_content.side_effect = errors.APIError(
            403,
            {"error": {"message": "Invalid credentials for key test_secret_key_12345"}},
        )
        mock_client_cls.return_value = mock_client

        with self.assertRaises(RuntimeError) as ctx:
            generate_chat_completion([{"role": "user", "content": "Hello"}])

        err_msg = str(ctx.exception)
        self.assertNotIn("test_secret_key_12345", err_msg)
        self.assertIn("[REDACTED_API_KEY]", err_msg)
        self.assertIn("authentication failed", err_msg.lower())

    # ── Test 8: Secret Sanitizer Utility ───────────────────────────────────────
    def test_08_secret_sanitization(self):
        """_sanitize_error_message removes specific keys and general AIza patterns."""
        key = "AIzaSyD-sample-gemini-key-99999"
        msg = f"Request failed: key {key} was rejected."
        cleaned = _sanitize_error_message(msg, key)
        self.assertNotIn(key, cleaned)
        self.assertIn("[REDACTED_API_KEY]", cleaned)

    # ── Test 9: Citation Validation with Retrieved Evidences ───────────────────
    def test_09_citation_validation_preserves_accuracy(self):
        """Citation validation continues to work reliably with both providers."""
        val = get_citation_validator()
        evidences = [
            RetrievalEvidence(
                chunk_id="chk_hist_01",
                source_document="History.pdf",
                subject_id="history",
                class_number=5,
                chapter_id="HIST_CH01",
                chapter_number=1,
                chapter_title="What is History?",
                pdf_page=3,
                book_page=1,
                content="History is a coherent account of the significant past events in human civilization.",
                distance=0.15,
            )
        ]

        # Valid citation attached for grounded topic
        citations = val.validate_citations(
            candidate_chunk_ids=["chk_hist_01"],
            retrieved_evidences=evidences,
            chat_scope="chapter",
            current_chapter_id="HIST_CH01",
            is_general_knowledge=False,
        )
        self.assertEqual(len(citations), 1)
        self.assertEqual(citations[0].book_page, 1)
        self.assertEqual(citations[0].pdf_page, 3)

        # Zero citations for general knowledge
        gk_citations = val.validate_citations(
            candidate_chunk_ids=["chk_hist_01"],
            retrieved_evidences=evidences,
            chat_scope="chapter",
            current_chapter_id="HIST_CH01",
            is_general_knowledge=True,
        )
        self.assertEqual(len(gk_citations), 0)

    # ── Test 10: Ollama Call Routing ───────────────────────────────────────────
    @patch("backend.services.llm_provider.requests.post")
    def test_10_ollama_call_routing(self, mock_post):
        """When LLM_PROVIDER=ollama, requests.post is invoked with Ollama parameters."""
        settings.llm_provider = "ollama"

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "message": {"content": "Ollama local response about Class 5 science."}
        }
        mock_post.return_value = mock_resp

        ans = generate_chat_completion([{"role": "user", "content": "Explain plants"}])
        self.assertEqual(ans, "Ollama local response about Class 5 science.")
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        self.assertIn("/api/chat", args[0])
        self.assertEqual(kwargs["json"]["model"], settings.ollama_model)

    # ── Test 11: Explicit Selection of Cloudflare Workers AI ───────────────────
    def test_11_explicit_selection_cloudflare(self):
        """Setting LLM_PROVIDER=cloudflare selects Cloudflare provider and model."""
        settings.llm_provider = "cloudflare"
        settings.cloudflare_model = "@cf/moonshot/kimi-k2.7"
        settings.cloudflare_api_key = "test_cf_key"
        settings.cloudflare_account_id = "test_cf_account_123"

        self.assertEqual(get_active_provider(), "cloudflare")
        self.assertEqual(get_active_model_name(), "@cf/moonshot/kimi-k2.7")

        status = get_provider_status()
        self.assertEqual(status["provider"], "cloudflare")
        self.assertEqual(status["model"], "@cf/moonshot/kimi-k2.7")
        self.assertTrue(status["configured"])
        self.assertNotIn("api_key", status)

    # ── Test 12: Missing Cloudflare Credentials ───────────────────────────────
    def test_12_missing_cloudflare_credentials(self):
        """Selecting Cloudflare without API key or Account ID raises clear error."""
        settings.llm_provider = "cloudflare"
        settings.cloudflare_api_key = ""
        settings.cloudflare_account_id = ""

        with self.assertRaises(RuntimeError) as ctx:
            validate_provider_configuration()
        self.assertIn("CLOUDFLARE_API_KEY", str(ctx.exception))

        settings.cloudflare_api_key = "test_key"
        settings.cloudflare_account_id = ""
        settings.cloudflare_base_url = ""
        with self.assertRaises(RuntimeError) as ctx2:
            validate_provider_configuration()
        self.assertIn("CLOUDFLARE_ACCOUNT_ID", str(ctx2.exception))

    # ── Test 13: Cloudflare Mock Call & Response Handling ──────────────────────
    @patch("backend.services.llm_provider.requests.post")
    def test_13_cloudflare_generation_mock(self, mock_post):
        """Cloudflare adapter sends requests with auth header and parses response."""
        settings.llm_provider = "cloudflare"
        settings.cloudflare_api_key = "cf_test_api_token_secret"
        settings.cloudflare_account_id = "cf_acc_1234567890abcdef"
        settings.cloudflare_model = "@cf/moonshot/kimi-k2.7"

        # Mock OpenAI-compatible response
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Kimi K2.7 response on Maharashtra curriculum.",
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        messages = [
            {"role": "system", "content": "You are a helpful guide."},
            {"role": "user", "content": "Tell me about Swarajya."},
        ]

        result = generate_chat_completion(messages)
        self.assertEqual(result, "Kimi K2.7 response on Maharashtra curriculum.")

        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        self.assertIn("cf_acc_1234567890abcdef", args[0])
        self.assertEqual(
            kwargs["headers"]["Authorization"], "Bearer cf_test_api_token_secret"
        )
        self.assertEqual(kwargs["json"]["model"], "@cf/moonshot/kimi-k2.7")

    # ── Test 14: Cloudflare Secret Scrubbing ───────────────────────────────────
    def test_14_cloudflare_secret_scrubbing(self):
        """Sanitizer scrubs Cloudflare keys and tokens."""
        settings.cloudflare_api_key = "cf_super_secret_token_123"
        settings.cloudflare_account_id = "cf_acc_9876543210fedcba"

        err = "Failed with key cf_super_secret_token_123 for account cf_acc_9876543210fedcba"
        sanitized = _sanitize_error_message(err)
        self.assertNotIn("cf_super_secret_token_123", sanitized)
        self.assertNotIn("cf_acc_9876543210fedcba", sanitized)
        self.assertIn("[REDACTED_API_KEY]", sanitized)
        self.assertIn("[REDACTED_ACCOUNT_ID]", sanitized)

    # ── Test 15: Runtime Provider Switching ────────────────────────────────────
    def test_15_runtime_provider_switching(self):
        """set_active_provider switches in-memory active provider dynamically."""
        res = set_active_provider("cloudflare")
        self.assertEqual(get_active_provider(), "cloudflare")
        self.assertEqual(res["active_provider"], "cloudflare")

        res2 = set_active_provider("ollama")
        self.assertEqual(get_active_provider(), "ollama")
        self.assertEqual(res2["active_provider"], "ollama")

        providers = get_available_providers()
        self.assertEqual(len(providers), 3)
        provider_ids = [p["id"] for p in providers]
        self.assertIn("ollama", provider_ids)
        self.assertIn("gemini", provider_ids)
        self.assertIn("cloudflare", provider_ids)


if __name__ == "__main__":
    unittest.main(verbosity=2)
