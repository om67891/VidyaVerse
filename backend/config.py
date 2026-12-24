"""
Central configuration for the Class 5 chatbot backend.
Values can be overridden via environment variables or a .env file.
"""
from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root is two levels above this file: backend/config.py → backend/ → project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Paths ──────────────────────────────────────────────────────────────
    project_root: Path = PROJECT_ROOT
    vectorstore_path: Path = PROJECT_ROOT / "vectorstore" / "class5_chatbot"
    subjects_base_path: Path = PROJECT_ROOT
    upload_dir: Path = PROJECT_ROOT / "data" / "uploads"

    # ── Upload Limits ──────────────────────────────────────────────────────
    max_upload_size_bytes: int = 50 * 1024 * 1024  # 50 MB default max upload

    # ── ChromaDB ───────────────────────────────────────────────────────────
    chroma_collection_name: str = "class5_evs_chapters"
    history_collection_name: str = "history_master"
    history_pdf_path: Path = PROJECT_ROOT / "History" / "History.pdf"
    math_collection_name: str = "mathematics_master"
    math_pdf_path: Path = PROJECT_ROOT / "Maths" / "Mathematics.pdf"
    faculty_collection_name: str = "faculty_uploads"

    # ── Database & Media ───────────────────────────────────────────────────
    database_path: Path = PROJECT_ROOT / "data" / "vidyaverse.db"
    media_dir: Path = PROJECT_ROOT / "data" / "media"
    versioned_vectorstore_path: Path = PROJECT_ROOT / "vectorstore" / "v2_cosine"
    std4_textbooks_dir: Path = PROJECT_ROOT / "data" / "textbooks" / "standard-4"
    std4_manifest_path: Path = PROJECT_ROOT / "data" / "textbooks" / "standard-4" / "manifest.json"

    # ── YouTube Data API v3 (Server-Side Video Verification Only) ──────────
    youtube_api_key: str = ""
    youtube_timeout: int = 15

    # ── Vakyam AI Text-to-Speech (Server-Side TTS Only) ────────────────────
    vakyam_api_key: str = ""
    vakyam_base_url: str = "https://api.vakyam.ai"
    vakyam_model_id: str = "raaga-v1"
    vakyam_male_voice: str = "Vikram"
    vakyam_female_voice: str = "Archana"
    vakyam_timeout: int = 30

    # ── Embedding & Reranker models ────────────────────────────────────────
    embedding_model_name: str = "intfloat/multilingual-e5-small"
    reranker_model_name: str = "BAAI/bge-reranker-v2-m3"
    enable_reranker: bool = False  # Lazy on-demand benchmark/execution

    # ── Deployment / Security / Auth ───────────────────────────────────────
    environment: str = "development"  # "development" | "production"
    enable_demo_accounts: bool = True  # Disabled automatically when environment == "production"
    offline_strict_mode: bool = False
    auth_cookie_name: str = "vidyaverse_session"
    auth_csrf_cookie_name: str = "vidyaverse_csrf"
    auth_session_ttl_hours: int = 24
    auth_secret_key: str = ""
    auth_cookie_secure: bool = False  # Enable True behind HTTPS reverse proxy
    default_school_id: str = "school_default"
    max_concurrent_inferences: int = 3
    rate_limit_login_per_min: int = 20
    rate_limit_chat_per_min: int = 60
    rate_limit_upload_per_min: int = 20

    # ── LLM Provider Configuration (Kimi-Only Prototype Mode) ──────────────
    llm_provider: str = "groq"
    groq_api_key: str = ""
    groq_model: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_timeout: int = 60
    groq_daily_token_budget: int = 200000
    groq_demo_reserve_pct: float = 30.0
    # Inactive adapter settings retained for compatibility
    kimi_only_mode: bool = True  # Disable silent fallback to Ollama/Gemini/Grok when True

    # ── Moonshot AI Kimi (Primary Connected Mode) ──────────────────────────
    moonshot_api_key: str = ""
    kimi_api_key: str = ""
    kimi_base_url: str = "https://api.moonshot.ai/v1"
    kimi_model: str = "kimi-k2.5"
    kimi_fast_model: str = "moonshot-v1-8k"
    kimi_reasoning_model: str = "kimi-k2-thinking"
    kimi_vision_model: str = "moonshot-v1-8k-vision-preview"
    kimi_timeout: int = 60
    kimi_daily_token_budget: int = 250000
    kimi_demo_reserve_pct: float = 30.0  # Reserve >= 30% daily quota for manual demos
    kimi_enable_response_cache: bool = True

    # ── Optional Grok (xAI) Adapter (Not Required) ─────────────────────────
    xai_api_key: str = ""
    grok_api_key: str = ""
    grok_base_url: str = "https://api.x.ai/v1"
    grok_model: str = "grok-3-mini"
    grok_fast_model: str = "grok-3-mini"
    grok_reasoning_model: str = "grok-3"
    grok_vision_model: str = "grok-2-vision-1212"
    grok_image_model: str = "grok-2-image"
    grok_video_model: str = ""
    grok_timeout: int = 60
    grok_daily_token_budget: int = 250000

    # ── Ollama ─────────────────────────────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:4b"     # Upgraded from 1.7b — ~2.5 GB Q4 quantized
    ollama_timeout: int = 180  # seconds (4b is slower; conservative for 8 GB RAM)

    # ── Gemini API ─────────────────────────────────────────────────────────
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout: int = 60  # seconds

    # ── Cloudflare Workers AI ──────────────────────────────────────────────
    cloudflare_api_key: str = ""
    cloudflare_account_id: str = ""
    cloudflare_model: str = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    cloudflare_vision_model: str = "@cf/meta/llama-3.2-11b-vision-instruct"
    cloudflare_image_model: str = "@cf/black-forest-labs/flux-1-schnell"
    cloudflare_base_url: str = ""  # optional override; defaults to https://api.cloudflare.com/client/v4/accounts/{id}/ai/v1
    cloudflare_timeout: int = 60  # seconds

    llm_max_output_tokens: int = 2048  # Generous token budget for detailed, complete responses

    # ── RAG parameters ─────────────────────────────────────────────────────
    rag_top_k: int = 5
    rag_similarity_threshold: float = 1.5   # Legacy L2 cutoff; v2 uses normalized cosine similarity
    rag_min_cosine_similarity: float = 0.55
    rag_max_context_chars: int = 4000

    # ── Chunking ───────────────────────────────────────────────────────────
    chunk_size: int = 800        # characters
    chunk_overlap: int = 150     # characters

    # ── CORS ───────────────────────────────────────────────────────────────
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def effective_kimi_api_key(self) -> str:
        return (self.moonshot_api_key or self.kimi_api_key or os.environ.get("MOONSHOT_API_KEY", "") or os.environ.get("KIMI_API_KEY", "")).strip()

    @property
    def effective_grok_api_key(self) -> str:
        return (self.xai_api_key or self.grok_api_key or os.environ.get("XAI_API_KEY", "") or os.environ.get("GROK_API_KEY", "")).strip()

    @property
    def is_demo_mode(self) -> bool:
        return self.environment.strip().lower() != "production" and bool(self.enable_demo_accounts)


# Singleton instance used across all modules
settings = Settings()
