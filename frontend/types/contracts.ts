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
  | "safety_blocked"
  | "outage_fallback"
  | "error";

export interface ChapterContextStatus {
  loaded: boolean;
  retrieval_mode?: "chapter_full" | "dynamic_question";
  action?: "loaded" | "generated" | "dynamic_query";
  generated_embeddings?: number;
  pdf_source?: string | null;
  page_range?: string | null;
  subject_id: string;
  chapter_id: string | null;
  board_id?: string;
  standard?: number | null;
  chunk_count?: number;
  embedding_count?: number;
  embedding_dim?: number;
  faculty_chunk_count?: number;
  total_chars?: number;
  used_chunks?: number;
  scored_embeddings?: number;
  matched_chapters?: string[];
  full_chapter_context?: boolean;
  cache_hit?: boolean;
  strict_chapter_isolation?: boolean;
  chapter_title?: string;
  subject_name?: string;
  canonical_persona_id?: string;
  error?: string;
}

export type LanguageCode = "en" | "hi" | "mr";
export type LengthPreference = "short" | "standard" | "detailed";
export type GenderCode = "male" | "female";

export interface UserProfile {
  user_id: string;
  username: string;
  display_name: string;
  role: UserRole;
  school_id: string;
  standard?: number | null;
  board_id?: string | null;
  preferred_language: LanguageCode;
  gender?: GenderCode | null;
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
  launch_chapter_id?: string | null;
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
  chapter_context?: ChapterContextStatus | null;
}

// ── Standard IV Syllabus Contracts ───────────────────────────────────────────

export interface Std4Slide {
  slide_id: string;
  slide_number: number;
  role: string;
  title: string;
  body: string;
  interaction_prompt?: string;
  visual_hint?: string;
  visual_payload?: Record<string, unknown>;
  source_pages: number[];
  language: string;
}

export interface Std4Deck {
  deck_id: string;
  subject_id: string;
  chapter_id: string;
  version: number;
  status: string;
  source_pages: number[];
  slides: Std4Slide[];
}

export interface Std4Progress {
  subject_id: string;
  chapter_id: string;
  deck_version: number;
  viewed_slide_numbers: number[];
  viewed_slide_ids: string[];
  viewed_count: number;
  missing_slide_numbers: number[];
  last_slide_number: number;
  active_seconds_per_slide: Record<string, number>;
  total_slide_seconds: number;
  completion_pct: number;
  quiz_unlocked: boolean;
  completed: boolean;
  completed_at?: string | null;
  last_score?: number | null;
  best_score?: number | null;
  attempt_count: number;
  last_activity_at?: string | null;
}

export interface Std4VideoInfo {
  subject_id: string;
  chapter_id: string;
  youtube_video_id: string;
  title: string;
  channel_title: string;
  language: string;
  review_status: string;
  made_for_kids: "true" | "false" | "unknown";
  tracking_allowed: boolean;
  tracking_label: string;
  can_play: boolean;
  fallback_available: boolean;
  fallback_message?: string | null;
  student_watch_seconds?: number | null;
  student_replay_seconds?: number | null;
  student_watch_hms: string;
  last_position_seconds: number;
}

export interface Std4QuizLock {
  locked: boolean;
  attempt_id?: string;
  subject_id?: string;
  chapter_id?: string;
  chapter_title?: string;
  deck_version?: number;
  started_at?: string;
  resume_url?: string;
  message?: string;
}

export interface Std4QuizQuestion {
  question_id: string;
  question_number: number;
  slide_number: number;
  source_pages: number[];
  prompt: string;
  options: string[];
}

export interface Std4QuizAttempt {
  attempt_id: string;
  subject_id: string;
  chapter_id: string;
  deck_version: number;
  status: string;
  resumed?: boolean;
  questions: Std4QuizQuestion[];
  answers: Record<string, number>;
  started_at: string;
}

export interface Std4QuizReviewItem {
  question_id: string;
  question_number: number;
  slide_number: number;
  source_pages: number[];
  prompt: string;
  options: string[];
  selected_index: number | null;
  correct_index: number;
  is_correct: boolean;
  explanation: string;
}

export interface Std4QuizResult {
  attempt_id: string;
  subject_id: string;
  chapter_id: string;
  deck_version: number;
  status: string;
  score: number;
  max_score: number;
  completion_pct: number;
  completed: boolean;
  submitted_at: string;
  chat_unlocked: boolean;
  review: Std4QuizReviewItem[];
}

export interface Std4ChapterExperienceResponse {
  subject: { subject_id: string; name: string; standard: number; language: string };
  chapter: import("@/types").Chapter;
  deck: Std4Deck | null;
  progress: Std4Progress;
  video: Std4VideoInfo;
  quiz_lock: Std4QuizLock;
  active_quiz_attempt?: Std4QuizAttempt | null;
  last_quiz_result?: Std4QuizResult | null;
}

export interface Std4FacultyProgressRow {
  student_id: string;
  student_username: string;
  student_name: string;
  classroom_id: string;
  classroom_name: string;
  subject_id: string;
  subject_name: string;
  chapter_id: string;
  chapter_number: number;
  chapter_title: string;
  completion_pct: number;
  completion_status: "completed" | "quiz_ready" | "in_progress" | "not_started";
  distinct_slides_viewed: number; scene_count:number;
  last_slide_number: number;
  active_seconds_per_slide: Record<string, number>;
  total_slide_seconds: number;
  total_slide_hms: string;
  video_tracking_status: "tracked" | "zero" | "unavailable";
  video_watch_hms: string;
  video_watch_seconds: number | null;
  quiz_state: string;
  score_out_of_10: number | null;
  best_score_out_of_10: number | null;
  attempt_count: number;
  questions_asked_from_chapter: number;
  last_activity_at: string | null;
  completed_at: string | null;
}

export interface Std4FacultyProgressResponse {
  rows: Std4FacultyProgressRow[];
  subject_question_totals: Array<{
    student_id: string;
    student_name: string;
    subject_id: string;
    subject_name: string;
    total_questions: number;
    chapter_attributed_questions: number;
    unassigned_whole_book_questions: number;
  }>;
  filters: {
    classrooms: Array<{ classroom_id: string; name: string; standard: number; section: string }>;
    students: Array<{ student_id: string; display_name: string; classroom_id: string; classroom_name: string }>;
    subjects: Array<{ subject_id: string; name: string; chapters_count: number }>;
  };
}
