/**
 * Canonical TypeScript API contracts mirrored from backend/schemas_v2.py.
 */

export type UserRole = "student" | "faculty" | "admin";
export type ScopeType = "subject" | "chapter" | "topic" | "assessment" | "story";
export type ResponseMode =
  | "textbook_grounded"
  | "general_knowledge"
  | "mixed"
  | "verified_math"
  | "insufficient_evidence"
  | "guided_story"
  | "outage_fallback"
  | "error";

export type LanguageCode = "en" | "hi" | "mr";
export type LengthPreference = "short" | "standard" | "detailed";

export interface UserProfile {
  user_id: string;
  username: string;
  display_name: string;
  role: UserRole;
  school_id: string;
  standard?: number | null;
  board_id?: string | null;
  preferred_language: LanguageCode;
  is_admin: boolean;
  is_active: boolean;
}

export interface AuthSessionResponse {
  authenticated: boolean;
  user?: UserProfile | null;
  csrf_token?: string | null;
  expires_at?: string | null;
}

export interface ScopeSpec {
  board_id: string;
  standard?: number | null;
  subject_id: string;
  chapter_id?: string | null;
  topic_id?: string | null;
  scope_type: ScopeType;
}

export interface CitationItem {
  evidence_id: string;
  chunk_id?: string | null;
  source_id?: string | null;
  title: string;
  book_edition?: string | null;
  chapter_id?: string | null;
  chapter_title?: string | null;
  physical_page?: number | null;
  printed_page?: string | null;
  score: number;
  snippet: string;
  preview_url?: string | null;
  source_type: "textbook" | "faculty_approved" | "persona_fact";
}

export interface ActionSpec {
  action_id: string;
  kind:
    | "follow_up"
    | "hint"
    | "worked_example"
    | "draw_diagram"
    | "quiz_start"
    | "story_choice"
    | "story_resume"
    | "open_chapter"
    | "switch_length"
    | "retry";
  label: string;
  originating_message_id?: string | null;
  stage?: string | null;
  params: Record<string, unknown>;
}

export type BlockType =
  | "text"
  | "math_steps"
  | "svg_diagram"
  | "timeline"
  | "family_tree"
  | "map_view"
  | "science_diagram"
  | "quiz"
  | "callout"
  | "citation_preview"
  | "media_job";

export interface ResponseBlock {
  block_id: string;
  type: BlockType;
  title?: string | null;
  payload: Record<string, unknown>;
}

export interface CanonicalChatRequest {
  conversation_id?: string | null;
  client_message_id?: string | null;
  text: string;
  scope?: ScopeSpec | null;
  persona_id?: string | null;
  attachment_ids?: string[];
  action_id?: string | null;
  action_params?: Record<string, unknown>;
  language?: LanguageCode;
  length_preference?: LengthPreference;
}

export interface CanonicalChatResponse {
  message_id: string;
  conversation_id: string;
  speaker_persona_id: string;
  speaker_display_name: string;
  scope: ScopeSpec;
  mode: ResponseMode;
  blocks: ResponseBlock[];
  citations: CitationItem[];
  actions: ActionSpec[];
  quiz?: Record<string, unknown> | null;
  progress?: Record<string, unknown> | null;
  media_jobs: Array<Record<string, unknown>>;
  status: "completed" | "partial" | "cancelled" | "failed";
  error_code?: string | null;
  error_message?: string | null;
  model_provider?: string | null;
  model_id?: string | null;
  latency_ms?: number | null;
}
