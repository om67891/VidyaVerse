// API client — all calls go through here.
// Backend URL is read from NEXT_PUBLIC_API_URL (defaults to http://localhost:8000)

import type {
  Subject,
  Chapter,
  ChatRequest,
  ChatResponse,
  HealthResponse,
  IndexStatusResponse,
} from "@/types";

import type {
  AuthSessionResponse,
  CanonicalChatRequest,
  CanonicalChatResponse,
  ChapterContextStatus,
  GenderCode,
  Std4ChapterExperienceResponse,
  Std4FacultyProgressResponse,
  Std4Progress,
  Std4QuizAttempt,
  Std4QuizLock,
  Std4QuizResult,
} from "@/types/contracts";

export class ApiError extends Error {
  status: number;
  data: Record<string, unknown> | null;
  quiz_lock?: Std4QuizLock | null;

  constructor(
    message: string,
    status: number,
    data: Record<string, unknown> | null = null,
    quizLock: Std4QuizLock | null = null
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
    this.quiz_lock = quizLock;
  }
}

const BASE_URL =
  typeof window !== "undefined"
    ? ""
    : process.env.BACKEND_INTERNAL_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

let _cachedCsrfToken: string | null = null;

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const parts = document.cookie.split("; ");
  for (const part of parts) {
    const idx = part.indexOf("=");
    if (idx > 0 && part.slice(0, idx) === name) {
      return decodeURIComponent(part.slice(idx + 1));
    }
  }
  return null;
}

export function setCsrfTokenCache(token: string | null) {
  _cachedCsrfToken = token;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const headers: Record<string, string> = isFormData
    ? {}
    : { "Content-Type": "application/json" };

  const method = (init?.method || "GET").toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = getCookie("vidyaverse_csrf") || _cachedCsrfToken;
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  if (init?.headers) {
    Object.assign(headers, init.headers);
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    credentials: "include",
    headers,
  });
  if (!res.ok) {
    let detailMsg = `HTTP ${res.status}`;
    let parsedData: Record<string, unknown> | null = null;
    let quizLock: Std4QuizLock | null = null;
    try {
      const body = await res.json();
      if (body && typeof body.detail === "object" && body.detail !== null) {
        parsedData = body.detail as Record<string, unknown>;
        detailMsg = String(parsedData.message || detailMsg);
        if (parsedData.quiz_lock) {
          quizLock = parsedData.quiz_lock as Std4QuizLock;
        }
      } else if (body?.detail) {
        detailMsg = String(body.detail);
      }
    } catch {}
    throw new ApiError(detailMsg, res.status, parsedData, quizLock);
  }
  return res.json();
}

export const api = {
  request<T>(path: string, init?: RequestInit): Promise<T> {
    return apiFetch<T>(path, init);
  },

  health(): Promise<HealthResponse> {
    return apiFetch("/api/health");
  },

  getSubjects(): Promise<Subject[]> {
    return apiFetch("/api/subjects");
  },

  getSubject(subjectId: string): Promise<Subject> {
    return apiFetch(`/api/subjects/${subjectId}`);
  },

  getChapters(subjectId: string): Promise<Chapter[]> {
    return apiFetch(`/api/subjects/${subjectId}/chapters`);
  },

  getChapter(chapterId: string): Promise<Chapter> {
    return apiFetch(`/api/chapters/${chapterId}`);
  },

  chat(req: ChatRequest): Promise<ChatResponse> {
    return apiFetch("/api/chat", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  indexStatus(): Promise<IndexStatusResponse> {
    return apiFetch("/api/index/status");
  },

  getPersonas(subjectId?: string, chapterId?: string): Promise<import("@/types").Persona[]> {
    const params = new URLSearchParams();
    if (subjectId) params.set("subject_id", subjectId);
    if (chapterId) params.set("chapter_id", chapterId);
    const q = params.toString() ? `?${params.toString()}` : "";
    return apiFetch(`/api/personas${q}`);
  },

  // ── History Learning Prototype ─────────────────────────────────────────────

  startHistorySession(sessionId?: string): Promise<import("@/types").HistorySessionState> {
    const query = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    return apiFetch(`/api/history/session/start${query}`);
  },

  historyAction(req: {
    session_id: string;
    action_type: string;
    choice_id?: string;
    selected_index?: number;
    lesson_id?: string;
  }): Promise<import("@/types").HistorySessionState> {
    return apiFetch("/api/history/action", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  historyAsk(req: { session_id: string; question: string }): Promise<import("@/types").HistorySessionState> {
    return apiFetch("/api/history/ask", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  getHistoryMap(): Promise<import("@/types").LessonNode[]> {
    return apiFetch("/api/history/map");
  },

  historyStatus(): Promise<{
    collection_name: string;
    total_chunks: number;
    pdf_path: string;
    pdf_exists: boolean;
    status: string;
  }> {
    return apiFetch("/api/history/status");
  },

  // ── Part 04: Persistent Conversations & Interactive Tutoring ───────────────

  createConversation(req: {
    subject_id: string;
    chat_scope: "subject" | "chapter";
    chapter_id?: string | null;
    persona_id: string;
    title?: string;
  }): Promise<Record<string, unknown>> {
    return apiFetch("/api/conversations", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  listConversations(params?: {
    subject_id?: string;
    chat_scope?: string;
    chapter_id?: string;
    limit?: number;
  }): Promise<Array<Record<string, unknown>>> {
    const q = new URLSearchParams();
    if (params?.subject_id) q.set("subject_id", params.subject_id);
    if (params?.chat_scope) q.set("chat_scope", params.chat_scope);
    if (params?.chapter_id) q.set("chapter_id", params.chapter_id);
    if (params?.limit) q.set("limit", String(params.limit));
    const qs = q.toString() ? `?${q.toString()}` : "";
    return apiFetch(`/api/conversations${qs}`);
  },

  getConversation(conversationId: string): Promise<Record<string, unknown>> {
    return apiFetch(`/api/conversations/${encodeURIComponent(conversationId)}`);
  },

  sendMessage(
    conversationId: string,
    req: {
      message: string;
      action_payload?: Record<string, unknown>;
      response_mode?: string;
      question_format?: string;
    }
  ): Promise<Record<string, unknown>> {
    return apiFetch(`/api/conversations/${encodeURIComponent(conversationId)}/messages`, {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  deleteConversation(conversationId: string): Promise<Record<string, unknown>> {
    return apiFetch(`/api/conversations/${encodeURIComponent(conversationId)}`, {
      method: "DELETE",
    });
  },

  getLearningMap(subjectId: string, chapterId: string): Promise<Record<string, unknown>> {
    return apiFetch(`/api/learning-map/${encodeURIComponent(subjectId)}/${encodeURIComponent(chapterId)}`);
  },

  getGlossary(subjectId: string, chapterId?: string): Promise<Array<Record<string, unknown>>> {
    const q = chapterId ? `?chapter_id=${encodeURIComponent(chapterId)}` : "";
    return apiFetch(`/api/glossary/${encodeURIComponent(subjectId)}${q}`);
  },

  getQuiz(subjectId: string, chapterId: string): Promise<Array<Record<string, unknown>>> {
    return apiFetch(`/api/quiz/${encodeURIComponent(subjectId)}/${encodeURIComponent(chapterId)}`);
  },

  validateQuiz(req: { question_id: string; selected_index: number }): Promise<Record<string, unknown>> {
    return apiFetch("/api/quiz/validate", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  validateMath(req: { operation: string; params: Record<string, unknown> }): Promise<Record<string, unknown>> {
    return apiFetch("/api/math/validate", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  // ── Faculty Upload & Ingestion ─────────────────────────────────────────────

  uploadFacultyPDF(formData: FormData): Promise<import("@/types").FacultyUploadResponse> {
    return apiFetch("/api/faculty/upload", {
      method: "POST",
      body: formData,
    });
  },

  getUploadedResource(resourceId: string): Promise<import("@/types").UploadedResource> {
    return apiFetch(`/api/faculty/uploads/${encodeURIComponent(resourceId)}`);
  },

  listUploadedResources(params?: {
    subject_id?: string;
    class_number?: number;
    status?: string;
  }): Promise<import("@/types").UploadedResource[]> {
    const q = new URLSearchParams();
    if (params?.subject_id) q.set("subject_id", params.subject_id);
    if (params?.class_number !== undefined) q.set("class_number", String(params.class_number));
    if (params?.status) q.set("status", params.status);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return apiFetch(`/api/faculty/uploads${qs}`);
  },

  deleteUploadedResource(resourceId: string): Promise<{ status: string; resource_id: string }> {
    return apiFetch(`/api/faculty/uploads/${encodeURIComponent(resourceId)}`, {
      method: "DELETE",
    });
  },

  reindexUploadedResource(resourceId: string): Promise<import("@/types").FacultyReindexResponse> {
    return apiFetch(`/api/faculty/uploads/${encodeURIComponent(resourceId)}/reindex`, {
      method: "POST",
    });
  },

  reviewUploadedResource(
    resourceId: string,
    review_status: "pending" | "approved" | "quarantined" | "revoked",
    reason?: string
  ): Promise<{ status: string; resource: import("@/types").UploadedResource }> {
    return apiFetch(`/api/faculty/uploads/${encodeURIComponent(resourceId)}/review`, {
      method: "POST",
      body: JSON.stringify({ review_status, reason }),
    });
  },

  // ── LLM Provider Switching ─────────────────────────────────────────────────

  getProviders(): Promise<import("@/types").LLMProvidersResponse> {
    return apiFetch("/api/llm/providers");
  },

  setProvider(provider: string): Promise<import("@/types").LLMProvidersResponse> {
    return apiFetch("/api/llm/provider", {
      method: "POST",
      body: JSON.stringify({ provider }),
    });
  },

  // ── Authentication & Sessions ──────────────────────────────────────────────

  async login(
    username: string,
    password: string,
    portal: "student" | "faculty",
    gender?: GenderCode | null
  ): Promise<AuthSessionResponse> {
    const body: Record<string, unknown> = { username, password, portal };
    if (gender === "male" || gender === "female") {
      body.gender = gender;
    }
    const res = await apiFetch<AuthSessionResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    });
    if (res.csrf_token) setCsrfTokenCache(res.csrf_token);
    return res;
  },

  async register(payload: {
    username: string;
    display_name: string;
    password: string;
    gender: GenderCode;
    standard?: number;
  }): Promise<AuthSessionResponse> {
    const res = await apiFetch<AuthSessionResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        standard: payload.standard ?? 4,
      }),
    });
    if (res.csrf_token) setCsrfTokenCache(res.csrf_token);
    return res;
  },

  async logout(): Promise<{ status: string }> {
    const res = await apiFetch<{ status: string }>("/api/auth/logout", {
      method: "POST",
    });
    setCsrfTokenCache(null);
    return res;
  },

  async getSession(): Promise<AuthSessionResponse> {
    const res = await apiFetch<AuthSessionResponse>("/api/auth/me");
    if (res.csrf_token) setCsrfTokenCache(res.csrf_token);
    return res;
  },

  getMyClassrooms(): Promise<{ classrooms: Array<Record<string, unknown>> }> {
    return apiFetch("/api/auth/my-classrooms");
  },

  renameConversation(
    conversationId: string,
    title: string
  ): Promise<{ status: string; conversation_id: string; title: string }> {
    return apiFetch(`/api/conversations/${encodeURIComponent(conversationId)}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    });
  },

  deleteV2Conversation(conversationId: string): Promise<{ status: string; conversation_id: string }> {
    return apiFetch(`/api/v2/conversations/${encodeURIComponent(conversationId)}`, {
      method: "DELETE",
    });
  },

  reviewFlashcard(cardId: string, quality: number): Promise<Record<string, unknown>> {
    return apiFetch(`/api/student/flashcards/${encodeURIComponent(cardId)}/review`, {
      method: "POST",
      body: JSON.stringify({ quality }),
    });
  },

  v2Chat(req: CanonicalChatRequest): Promise<CanonicalChatResponse> {
    return apiFetch("/api/v2/chat", {
      method: "POST",
      body: JSON.stringify(req),
    });
  },

  getCanonicalSubjectPersona(subjectId: string): Promise<{
    subject_id: string;
    persona_id: string;
    display_name: string;
    short_description: string;
  }> {
    return apiFetch(`/api/v2/subjects/${encodeURIComponent(subjectId)}/canonical-persona`);
  },

  preloadChapterEmbeddings(
    chapterId: string,
    payload: {
      subject_id?: string;
      board_id?: string;
      standard?: number | null;
      force_reload?: boolean;
      generate_if_missing?: boolean;
    }
  ): Promise<ChapterContextStatus> {
    return apiFetch(`/api/v2/chapters/${encodeURIComponent(chapterId)}/preload`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  importLegacyConversations(
    threads: Array<{
      legacy_key: string;
      subject_id: string;
      chapter_id?: string | null;
      persona_id: string;
      title?: string;
      messages: Array<Record<string, unknown>>;
    }>
  ): Promise<{ status: string; imported_count: number }> {
    return apiFetch("/api/v2/conversations/import-legacy", {
      method: "POST",
      body: JSON.stringify({ threads }),
    });
  },

  // ── Standard IV Syllabus, Slides, Video Tracking, Quiz Lock & Analytics ────

  getStd4Subjects(): Promise<{
    standard: number;
    board_id: string;
    medium: string;
    subjects: Array<
      Subject & {
        total_chapters: number;
        indexed_chapters: number;
        completed_chapters: number;
        readiness_status: string;
      }
    >;
  }> {
    return apiFetch("/api/std4/subjects");
  },

  getChapterExperience(
    subjectId: string,
    chapterId: string
  ): Promise<Std4ChapterExperienceResponse> {
    return apiFetch(
      `/api/std4/subjects/${encodeURIComponent(subjectId)}/chapters/${encodeURIComponent(chapterId)}/experience`
    );
  },

  recordSlideView(
    chapterId: string,
    payload: {
      subject_id: string;
      slide_number: number;
      active_seconds_delta?: number;
      deck_version?: number;
      client_event_id?: string;
    }
  ): Promise<{ progress: Std4Progress; quiz_lock: Std4QuizLock }> {
    return apiFetch(`/api/std4/chapters/${encodeURIComponent(chapterId)}/slides/view`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  trackChapterVideo(
    chapterId: string,
    payload: {
      subject_id: string;
      video_id: string;
      delta_seconds: number;
      position_seconds: number;
      is_replay?: boolean;
      client_event_id?: string;
    }
  ): Promise<{
    watched_seconds: number;
    replay_seconds: number;
    watched_hms: string;
    last_position_seconds: number;
  }> {
    return apiFetch(`/api/std4/chapters/${encodeURIComponent(chapterId)}/video/track`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  reportBrokenVideo(
    chapterId: string,
    subjectId: string,
    reason = "embed_error"
  ): Promise<{ swapped: boolean; new_video_id?: string; review_status: string }> {
    return apiFetch(`/api/std4/chapters/${encodeURIComponent(chapterId)}/video/report-broken`, {
      method: "POST",
      body: JSON.stringify({ subject_id: subjectId, reason }),
    });
  },

  startChapterQuiz(
    chapterId: string,
    subjectId: string
  ): Promise<{ attempt: Std4QuizAttempt; quiz_lock: Std4QuizLock }> {
    return apiFetch(`/api/std4/chapters/${encodeURIComponent(chapterId)}/quiz/start`, {
      method: "POST",
      body: JSON.stringify({ subject_id: subjectId }),
    });
  },

  saveQuizAnswer(
    attemptId: string,
    questionIndex: number,
    selectedIndex: number
  ): Promise<{ attempt_id: string; answers: Record<string, number>; answered_count: number }> {
    return apiFetch(`/api/std4/quiz-attempts/${encodeURIComponent(attemptId)}/answer`, {
      method: "POST",
      body: JSON.stringify({ question_index: questionIndex, selected_index: selectedIndex }),
    });
  },

  submitChapterQuiz(
    attemptId: string,
    answers?: Record<string, number>,
    idempotencyKey?: string
  ): Promise<Std4QuizResult> {
    return apiFetch(`/api/std4/quiz-attempts/${encodeURIComponent(attemptId)}/submit`, {
      method: "POST",
      body: JSON.stringify({ answers, idempotency_key: idempotencyKey }),
    });
  },

  getChatLock(): Promise<Std4QuizLock> {
    return apiFetch("/api/student/chat-lock");
  },

  openWholeBookHistoryThread(launchChapterId?: string): Promise<{
    conversation_id: string;
    subject_id: string;
    persona_id: string;
    title: string;
    reused: boolean;
  }> {
    return apiFetch("/api/std4/history/whole-book-thread", {
      method: "POST",
      body: JSON.stringify({ launch_chapter_id: launchChapterId || null }),
    });
  },

  getFacultyStd4Progress(params?: {
    classroom_id?: string;
    student_id?: string;
    subject_id?: string;
    chapter_id?: string;
    completion_status?: string;
  }): Promise<Std4FacultyProgressResponse> {
    const q = new URLSearchParams();
    if (params?.classroom_id) q.set("classroom_id", params.classroom_id);
    if (params?.student_id) q.set("student_id", params.student_id);
    if (params?.subject_id) q.set("subject_id", params.subject_id);
    if (params?.chapter_id) q.set("chapter_id", params.chapter_id);
    if (params?.completion_status) q.set("completion_status", params.completion_status);
    const qs = q.toString();
    return apiFetch(`/api/faculty/std4/progress${qs ? `?${qs}` : ""}`);
  },

  getFacultyStd4Videos(subjectId?: string, onlyUnresolved = false): Promise<{ videos: Array<Record<string, unknown>>; total: number; api_configured?: boolean }> {
    const q = new URLSearchParams();
    if (subjectId) q.set("subject_id", subjectId);
    if (onlyUnresolved) q.set("only_unresolved", "true");
    const qs = q.toString();
    return apiFetch(`/api/faculty/std4/videos${qs ? `?${qs}` : ""}`);
  },

  searchFacultyStd4Videos(subjectId: string, chapterId: string, query?: string): Promise<{ api_configured: boolean; candidates: Array<Record<string, unknown>>; message?: string }> {
    const q = new URLSearchParams({ subject_id: subjectId, chapter_id: chapterId });
    if (query) q.set("q", query);
    return apiFetch(`/api/faculty/std4/videos/search?${q.toString()}`);
  },

  saveFacultyStd4Video(
    chapterId: string,
    payload: {
      subject_id: string;
      youtube_video_id: string;
      review_status?: string;
      made_for_kids?: string;
      title?: string;
      channel_title?: string;
      educator_notes?: string;
      fallback_video_id?: string;
      verify_with_api?: boolean;
    }
  ): Promise<{ video: Record<string, unknown> }> {
    return apiFetch(`/api/faculty/std4/videos/${encodeURIComponent(chapterId)}`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};


