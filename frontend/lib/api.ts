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
} from "@/types/contracts";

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
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {}
    throw new Error(detail);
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
    portal: "student" | "faculty"
  ): Promise<AuthSessionResponse> {
    const res = await apiFetch<AuthSessionResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password, portal }),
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
};


