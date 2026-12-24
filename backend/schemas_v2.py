"""Canonical Pydantic v2 API contracts mirrored in frontend/types/contracts.ts."""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


UserRole = Literal["student", "faculty", "admin"]
ScopeType = Literal["subject", "chapter", "topic", "assessment", "story"]
ResponseMode = Literal[
    "textbook_grounded",
    "general_knowledge",
    "mixed",
    "verified_math",
    "insufficient_evidence",
    "guided_story",
    "safety_blocked",
    "outage_fallback",
    "error",
]
LanguageCode = Literal["en", "hi", "mr"]
LengthPreference = Literal["short", "standard", "detailed"]
GenderCode = Literal["male", "female"]


class UserProfile(BaseModel):
    user_id: str
    username: str
    display_name: str
    role: UserRole
    school_id: str
    standard: int | None = None
    board_id: str | None = None
    preferred_language: LanguageCode = "en"
    gender: GenderCode | None = None
    is_admin: bool = False
    is_active: bool = True


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=256)
    portal: Literal["student", "faculty"] = "student"
    gender: GenderCode | None = None


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=120)
    display_name: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=8, max_length=256)
    gender: GenderCode
    standard: int = 4
    preferred_language: LanguageCode = "en"


class AuthSessionResponse(BaseModel):
    authenticated: bool
    user: UserProfile | None = None
    csrf_token: str | None = None
    expires_at: str | None = None


class ScopeSpec(BaseModel):
    board_id: str = "maharashtra_ssc"
    standard: int | None = None
    subject_id: str
    chapter_id: str | None = None
    topic_id: str | None = None
    launch_chapter_id: str | None = None
    scope_type: ScopeType = "subject"


class CitationItem(BaseModel):
    evidence_id: str
    chunk_id: str | None = None
    source_id: str | None = None
    title: str
    book_edition: str | None = None
    chapter_id: str | None = None
    chapter_title: str | None = None
    physical_page: int | None = None
    printed_page: str | None = None
    score: float = 0.0
    snippet: str
    preview_url: str | None = None
    source_type: Literal["textbook", "faculty_approved", "persona_fact"] = "textbook"


class ActionSpec(BaseModel):
    action_id: str
    kind: Literal[
        "follow_up",
        "hint",
        "worked_example",
        "draw_diagram",
        "quiz_start",
        "story_choice",
        "story_resume",
        "open_chapter",
        "switch_length",
        "retry",
    ]
    label: str
    originating_message_id: str | None = None
    stage: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class ResponseBlock(BaseModel):
    block_id: str
    type: Literal[
        "text",
        "math_steps",
        "svg_diagram",
        "timeline",
        "family_tree",
        "map_view",
        "science_diagram",
        "quiz",
        "callout",
        "citation_preview",
        "media_job",
    ]
    title: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class TaskPlan(BaseModel):
    intent: str
    scope: ScopeSpec
    language: LanguageCode = "en"
    length_preference: LengthPreference = "standard"
    needs_rag: bool = True
    needs_math_solver: bool = False
    needs_visual: bool = False
    visual_kind: str | None = None
    referenced_entities: list[str] = Field(default_factory=list)
    allowed_tools: list[str] = Field(default_factory=list)
    safety_policy: Literal["student_standard", "strict_curriculum", "faculty_authoring"] = "student_standard"
    effort: Literal["low", "medium", "high"] = "medium"


class CanonicalChatRequest(BaseModel):
    conversation_id: str | None = None
    client_message_id: str | None = None
    text: str = Field(..., min_length=1, max_length=8000)
    scope: ScopeSpec | None = None
    persona_id: str | None = None
    attachment_ids: list[str] = Field(default_factory=list)
    action_id: str | None = None
    action_params: dict[str, Any] = Field(default_factory=dict)
    language: LanguageCode = "en"
    length_preference: LengthPreference = "standard"


class CanonicalChatResponse(BaseModel):
    message_id: str
    conversation_id: str
    speaker_persona_id: str
    speaker_display_name: str
    scope: ScopeSpec
    mode: ResponseMode
    blocks: list[ResponseBlock] = Field(default_factory=list)
    citations: list[CitationItem] = Field(default_factory=list)
    actions: list[ActionSpec] = Field(default_factory=list)
    quiz: dict[str, Any] | None = None
    progress: dict[str, Any] | None = None
    media_jobs: list[dict[str, Any]] = Field(default_factory=list)
    status: Literal["completed", "partial", "cancelled", "failed"] = "completed"
    error_code: str | None = None
    error_message: str | None = None
    model_provider: str | None = None
    model_id: str | None = None
    latency_ms: int | None = None
    chapter_context: dict[str, Any] | None = None
