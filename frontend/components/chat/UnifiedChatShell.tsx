"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import Image from "next/image";
import {
  Send,
  BookOpen,
  AlertTriangle,
  Loader2,
  X,
  FileText,
  Globe,
  Paperclip,
  Image as ImageIcon,
  RotateCcw,
  ChevronDown,
  Check,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import ChatSidebar, { type SidebarConversationItem } from "@/components/ChatSidebar";
import { SinglePersonaAvatar } from "@/components/Avatar";
import RichMarkdown from "@/components/RichMarkdown";
import DiagramBlockRenderer from "@/components/VisualLearning/DiagramBlockRenderer";
import QuizLockBanner, { useQuizChatLock } from "@/components/QuizLockBanner";
import { VoiceInputButton, SpeakTextButton } from "@/components/VoiceControls";
import { useAuth, getUserAvatarUrl } from "@/components/auth/AuthContext";
import { useToast } from "@/components/ui/ToastContext";
import { ApiError, api } from "@/lib/api";
import { chatStorage } from "@/lib/chatStorage";
import type { Chapter, Persona, Subject } from "@/types";
import type { ActionSpec, CitationItem, LanguageCode, LengthPreference, ResponseBlock } from "@/types/contracts";

interface ChatTurnMessage {
  message_id: string;
  role: "user" | "assistant";
  content: string;
  speaker_persona_id?: string | null;
  mode?: string;
  blocks?: ResponseBlock[];
  citations?: CitationItem[];
  actions?: ActionSpec[];
  model_provider?: string | null;
}

interface UnifiedChatShellProps {
  subjectId: string;
  chapterId?: string | null;
}

export default function UnifiedChatShell({ subjectId, chapterId = null }: UnifiedChatShellProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const urlPersonaParam = searchParams.get("persona");
  const urlConvParam = searchParams.get("conversationId");
  const resumeFlag = searchParams.get("resume") === "1";
  const launchChapterId = searchParams.get("launchChapterId");

  const { user, loading: authLoading } = useAuth();
  const { quizLock, setQuizLock } = useQuizChatLock();
  const toast = useToast();

  const [subject, setSubject] = useState<Subject | null>(null);
  const [chapter, setChapter] = useState<Chapter | null>(null);
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [activePersona, setActivePersona] = useState<Persona | null>(null);
  const [conversations, setConversations] = useState<SidebarConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<ChatTurnMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [sending, setSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [lengthPref, setLengthPref] = useState<LengthPreference>("standard");
  const [previewCitation, setPreviewCitation] = useState<Record<string, unknown> | null>(null);
  const [attachmentNote, setAttachmentNote] = useState<string | null>(null);
  const [attachmentIds, setAttachmentIds] = useState<string[]>([]);
  const [generatedMedia, setGeneratedMedia] = useState<{ job_id: string; caption?: string; asset_path?: string } | null>(null);
  const [hasLegacyThreads, setHasLegacyThreads] = useState(false);
  const [personaMenuOpen, setPersonaMenuOpen] = useState(false);
  const personaMenuRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const chatAbortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!personaMenuOpen) return;
    const onPointerDown = (ev: MouseEvent) => {
      if (personaMenuRef.current && !personaMenuRef.current.contains(ev.target as Node)) {
        setPersonaMenuOpen(false);
      }
    };
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") setPersonaMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [personaMenuOpen]);

  const chatScope = chapterId ? "chapter" : "subject";

  useEffect(() => {
    if (quizLock?.locked && chatAbortRef.current) {
      chatAbortRef.current.abort();
      chatAbortRef.current = null;
    }
  }, [quizLock]);

  const effectiveSending = sending && !quizLock?.locked;
  const effectivePreviewCitation = quizLock?.locked ? null : previewCitation;

  const scrollToBottom = () => {
    setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
  };

  // Load Subject, optional Chapter, and Persona list — default strictly to the general_tutor persona
  useEffect(() => {
    let active = true;
    async function initMeta() {
      try {
        const [subjData, chapData, pList] = await Promise.all([
          api.getSubject(subjectId),
          chapterId ? api.getChapter(chapterId) : Promise.resolve(null),
          api.getPersonas(subjectId, chapterId || undefined),
        ]);
        if (!active) return;
        setSubject(subjData);
        setChapter(chapData);
        setPersonas(pList);

        const defaultGeneral =
          pList.find((p) => p.persona_type === "general_tutor") || pList[0] || null;

        if (urlPersonaParam) {
          const val = await fetch(
            `/api/personas/validate?subject_id=${encodeURIComponent(subjectId)}${
              chapterId ? `&chapter_id=${encodeURIComponent(chapterId)}` : ""
            }&persona_id=${encodeURIComponent(urlPersonaParam)}`,
            { credentials: "include" }
          ).then((r) => r.json());
          if (!active) return;
          const matched = pList.find((p) => p.persona_id === val.resolved_persona_id) || defaultGeneral;
          setActivePersona(matched);
          if (val.notice) {
            toast.warning("Guide adjusted", String(val.notice));
          }
        } else {
          setActivePersona(defaultGeneral);
        }
      } catch (e) {
        if (active) {
          const msg = e instanceof Error ? e.message : "Failed to initialize chat.";
          setErrorMsg(msg);
          toast.error("Unable to load chat", msg);
        }
      }
    }
    void initMeta();
    return () => {
      active = false;
    };
  }, [subjectId, chapterId, urlPersonaParam, toast]);

  // Silently ensure/load chapter data behind the scenes for chapter-wise chats (zero UI mention)
  useEffect(() => {
    if (!user || !chapterId) return;
    api
      .preloadChapterEmbeddings(chapterId, {
        subject_id: subjectId,
        board_id: user.board_id || "maharashtra_ssc",
        standard: subject?.standard ?? undefined,
        generate_if_missing: true,
      })
      .catch(() => {});
  }, [user, subjectId, chapterId, subject?.standard]);

  // Load saved conversations list for sidebar
  const refreshConversations = useCallback(async () => {
    if (!user) return;
    try {
      const q = new URLSearchParams({
        subject_id: subjectId,
        chat_scope: chatScope,
      });
      if (chapterId) q.set("chapter_id", chapterId);
      const res = await fetch(`/api/v2/conversations?${q.toString()}`, { credentials: "include" });
      if (res.ok) {
        const data = await res.json();
        setConversations(data.conversations || []);
      }
    } catch {}
  }, [user, subjectId, chatScope, chapterId]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    async function initSidebarAndLegacy() {
      try {
        const q = new URLSearchParams({
          subject_id: subjectId,
          chat_scope: chatScope,
        });
        if (chapterId) q.set("chapter_id", chapterId);
        const res = await fetch(`/api/v2/conversations?${q.toString()}`, { credentials: "include" });
        if (active && res.ok) {
          const data = await res.json();
          setConversations(data.conversations || []);
        }
      } catch {}
      const scopedLegacy = chatStorage.getScopedConversations(chatScope, chapterId || subjectId);
      if (active) setHasLegacyThreads(scopedLegacy.length > 0);
    }
    void initSidebarAndLegacy();
    return () => {
      active = false;
    };
  }, [user, subjectId, chatScope, chapterId]);

  const handleImportLegacy = useCallback(async () => {
    const legacyList = chatStorage.getScopedConversations(chatScope, chapterId || subjectId);
    if (legacyList.length === 0) {
      setHasLegacyThreads(false);
      return;
    }
    try {
      const res = await api.importLegacyConversations(
        legacyList.map((c) => ({
          legacy_key: c.id,
          subject_id: c.subjectId || subjectId,
          chapter_id: c.scopeType === "chapter" ? c.scopeId : chapterId,
          persona_id: c.personaId || activePersona?.persona_id || "english_tutor",
          title: c.title,
          messages: (c.messages || []).map((m) => ({
            role: m.role,
            content: m.content,
            timestamp: m.timestamp,
          })),
        }))
      );
      setHasLegacyThreads(false);
      toast.success("Chats imported", `Imported ${res.imported_count} previous conversation(s).`);
      await refreshConversations();
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed to import history.";
      setErrorMsg(msg);
      toast.error("Import failed", msg);
    }
  }, [chatScope, chapterId, subjectId, activePersona, refreshConversations, toast]);

  // Every entry to a chapter-wise or subject-wise chat starts FRESH unless ?resume=1&conversationId= is explicitly passed.
  useEffect(() => {
    if (!user || personas.length === 0) return;
    if (!resumeFlag || !urlConvParam) {
      const raf = requestAnimationFrame(() => {
        setActiveConvId(undefined);
        setMessages([]);
      });
      return () => cancelAnimationFrame(raf);
    }

    let active = true;
    async function restore() {
      const res = await fetch(`/api/v2/conversations/${encodeURIComponent(urlConvParam!)}`, {
        credentials: "include",
      });
      if (!active || !res.ok) return;
      const conv = await res.json();
      if (!active) return;
      if (
        conv.subject_id !== subjectId ||
        (conv.chapter_id || null) !== chapterId ||
        !personas.some((p) => p.persona_id === conv.persona_id)
      ) {
        toast.info("New chat started", "That saved chat belongs to a different topic.");
        return;
      }
      setActiveConvId(conv.conversation_id);
      const matched = personas.find((p) => p.persona_id === conv.persona_id);
      if (matched) setActivePersona(matched);
      setMessages(
        (conv.messages || []).map((m: Record<string, unknown>) => ({
          message_id: String(m.message_id),
          role: m.role as "user" | "assistant",
          content: String(m.content || ""),
          speaker_persona_id: (m.speaker_persona_id as string) || conv.persona_id,
          mode: String(m.response_mode || m.mode || "textbook_grounded"),
          blocks: (m.blocks as ResponseBlock[]) || [],
          citations: (m.citations as CitationItem[]) || [],
          actions: (m.suggested_actions as ActionSpec[]) || [],
        }))
      );
    }
    void restore();
    return () => {
      active = false;
    };
  }, [user, resumeFlag, urlConvParam, personas, subjectId, chapterId, toast]);

  const handleSelectConversation = async (conv: SidebarConversationItem) => {
    setErrorMsg(null);
    if (sending) return;
    setAttachmentIds([]);
    setAttachmentNote(null);
    router.push(`?resume=1&conversationId=${encodeURIComponent(conv.conversation_id)}`);
  };

  const handleNewChat = () => {
    if (sending) return;
    const base = chapterId ? `/chat/${chapterId}` : `/chat/subject/${subjectId}`;
    const q = new URLSearchParams();
    if (activePersona?.persona_id) q.set("persona", activePersona.persona_id);
    if (chapterId) q.set("subject", subjectId);
    router.push(`${base}?${q.toString()}`);
    setAttachmentIds([]);
    setAttachmentNote(null);
    setActiveConvId(undefined);
    setMessages([]);
    setErrorMsg(null);
  };

  const handlePersonaChange = (newPersonaId: string) => {
    if (sending) return;
    const chosen = personas.find((p) => p.persona_id === newPersonaId);
    if (!chosen) return;
    setActivePersona(chosen);
    setActiveConvId(undefined);
    setMessages([]);
    setAttachmentIds([]);
    setAttachmentNote(null);
    setErrorMsg(null);
    const base = chapterId ? `/chat/${chapterId}` : `/chat/subject/${subjectId}`;
    const q = new URLSearchParams({ persona: newPersonaId });
    if (chapterId) q.set("subject", subjectId);
    router.push(`${base}?${q.toString()}`);
    toast.info("Guide changed", `Now chatting with ${chosen.name} in a new chat.`);
  };

  const handleSend = async (overrideText?: string, overrideLength?: LengthPreference) => {
    const cleanText = (overrideText ?? inputText).trim();
    if (!cleanText || sending || !activePersona || !user || quizLock?.locked) return;
    setErrorMsg(null);
    if (!overrideText) setInputText("");

    const clientMsgId = crypto.randomUUID();
    const outgoingAttachmentIds = [...attachmentIds];
    setMessages((prev) => [
      ...prev,
      { message_id: clientMsgId, role: "user", content: cleanText },
    ]);
    scrollToBottom();
    setSending(true);
    chatAbortRef.current?.abort();
    const ac = new AbortController();
    chatAbortRef.current = ac;

    try {
      const resp = await api.v2Chat({
        conversation_id: activeConvId || null,
        client_message_id: clientMsgId,
        text: cleanText,
        scope: {
          board_id: user.board_id || "maharashtra_ssc",
          standard: subject?.standard || null,
          subject_id: subjectId,
          chapter_id: chapterId || null,
          launch_chapter_id: launchChapterId || null,
          scope_type: chatScope,
        },
        persona_id: activePersona.persona_id,
        attachment_ids: outgoingAttachmentIds,
        language,
        length_preference: overrideLength || lengthPref,
      });

      if (ac.signal.aborted) return;

      setActiveConvId(resp.conversation_id);
      if (outgoingAttachmentIds.length > 0 && resp.status !== "failed") {
        setAttachmentIds([]);
        setAttachmentNote(null);
      }
      const textBlk = resp.blocks.find((b) => b.type === "text");
      const md = String(textBlk?.payload?.markdown || "");

      if (resp.mode === "safety_blocked") {
        toast.warning("Keep chat respectful", "Please ask a polite question related to your lesson.");
      }

      setMessages((prev) => [
        ...prev,
        {
          message_id: resp.message_id,
          role: "assistant",
          content: md,
          speaker_persona_id: resp.speaker_persona_id,
          mode: resp.mode,
          blocks: resp.blocks.filter((b) => b.type !== "text"),
          citations: resp.citations,
          actions: resp.actions,
          model_provider: resp.model_provider,
        },
      ]);
      void refreshConversations();
      scrollToBottom();
    } catch (e) {
      if (e instanceof ApiError && e.status === 423 && e.quiz_lock) {
        setQuizLock(e.quiz_lock);
        setErrorMsg(e.message);
        toast.warning("Quiz in progress", e.message);
      } else {
        const msg = e instanceof Error ? e.message : "Failed to send message.";
        setErrorMsg(msg);
        toast.error("Message failed", msg);
      }
    } finally {
      chatAbortRef.current = null;
      setSending(false);
    }
  };

  const openCitationPreview = async (chunkId?: string | null) => {
    if (!chunkId) return;
    try {
      const res = await fetch(`/api/citations/${encodeURIComponent(chunkId)}/preview`, { credentials: "include" });
      if (!res.ok) throw new Error("This reference is no longer available.");
      setPreviewCitation(await res.json());
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setErrorMsg(msg);
      toast.warning("Reference unavailable", msg);
    }
  };

  return (
    <div className="h-dvh flex flex-col overflow-hidden bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0]">
      <Navbar />

      {!authLoading && !user ? (
        <main className="flex-1 flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-[#FFFDF9] border border-[#E7DEC8] rounded-3xl p-7 text-center space-y-4 shadow-sm">
            <h1 className="text-xl font-bold text-[#2A2118]">Sign In to Start Chatting</h1>
            <p className="text-sm text-[#6E5F4E]">
              Sign in with your student account to ask questions and save your learning progress.
            </p>
            <Link
              href="/login"
              className="inline-flex items-center justify-center px-6 py-2.5 rounded-xl bg-[#B45309] text-white font-bold text-sm hover:bg-[#92400E]"
            >
              Sign In
            </Link>
          </div>
        </main>
      ) : (
        <div className="relative flex-1 min-h-0 flex overflow-hidden">
          <ChatSidebar
            conversations={conversations}
            activeConversationId={activeConvId}
            onSelectConversation={handleSelectConversation}
            onNewChat={handleNewChat}
            onRenameConversation={async (id, newTitle) => {
              await api.renameConversation(id, newTitle);
              void refreshConversations();
            }}
            onDeleteConversation={async (id) => {
              await api.deleteV2Conversation(id);
              if (activeConvId === id) handleNewChat();
              void refreshConversations();
            }}
            onImportLegacy={handleImportLegacy}
            hasLegacyThreads={hasLegacyThreads}
            scopeTitle={subject?.name || subjectId.toUpperCase()}
            scopeSubtitle={chapter ? `Ch ${chapter.chapter_number}: ${chapter.title}` : "Full Subject Chat"}
          />

          <main className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-gradient-to-b from-[#FAF7F0]/70 to-[#FFFDF9]">
            <QuizLockBanner lock={quizLock} className="mx-4 mt-3" />

            {/* Top-left avatar persona dropdown + clean language/detail controls */}
            <div className="border-b border-[#E7DEC8] px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 bg-[#FFFDF9]/90 backdrop-blur-xs relative z-20">
              <div className="relative flex items-center gap-3 min-w-0" ref={personaMenuRef}>
                <button
                  type="button"
                  id="chat-persona-select"
                  data-testid="chat-persona-select"
                  aria-label="Select guide persona"
                  aria-haspopup="listbox"
                  aria-expanded={personaMenuOpen}
                  disabled={sending || personas.length === 0 || Boolean(quizLock?.locked)}
                  onClick={() => setPersonaMenuOpen((open) => !open)}
                  className="flex items-center gap-2.5 pl-1.5 pr-3 py-1.5 rounded-2xl bg-[#FAF7F0] hover:bg-[#F3EFE6] border border-[#DDD2BC] hover:border-[#D97706] transition-all cursor-pointer disabled:opacity-60 min-w-0 shadow-2xs"
                >
                  <SinglePersonaAvatar
                    src={activePersona?.avatar_url || undefined}
                    name={activePersona?.name || "Guide"}
                    subjectId={subjectId}
                    size={38}
                    shape="circle"
                  />
                  <div className="text-left min-w-0 max-w-[200px] sm:max-w-[260px]">
                    <div className="text-sm font-bold text-[#2A2118] truncate leading-tight">
                      {activePersona?.name || "Select guide"}
                    </div>
                    <div className="text-[11px] text-[#7D6C58] truncate leading-tight">
                      {chapter ? `Chapter ${chapter.chapter_number}: ${chapter.title}` : subject?.name || "All Chapters"}
                    </div>
                  </div>
                  <ChevronDown
                    size={16}
                    className={`text-[#8B7862] shrink-0 transition-transform ${personaMenuOpen ? "rotate-180" : ""}`}
                  />
                </button>

                {personaMenuOpen && personas.length > 0 && (
                  <div
                    role="listbox"
                    aria-label="Available guides"
                    data-testid="chat-persona-menu"
                    className="absolute left-0 top-full mt-2 w-72 sm:w-80 max-w-[calc(100vw-2rem)] bg-[#FFFDF9] border border-[#E7DEC8] rounded-2xl shadow-[0_14px_32px_rgba(92,64,51,0.16)] p-1.5 z-50 space-y-0.5"
                  >
                    {personas.map((p) => {
                      const isSelected = p.persona_id === activePersona?.persona_id;
                      return (
                        <button
                          key={p.persona_id}
                          type="button"
                          role="option"
                          aria-selected={isSelected}
                          data-testid={`persona-option-${p.persona_id}`}
                          onClick={() => {
                            setPersonaMenuOpen(false);
                            if (!isSelected) handlePersonaChange(p.persona_id);
                          }}
                          className={`w-full flex items-center gap-3 px-2.5 py-2 rounded-xl text-left transition-colors cursor-pointer ${
                            isSelected
                              ? "bg-[#FEF3C7] text-[#2A2118] border border-[#FCD34D]"
                              : "hover:bg-[#FAF7F0] text-[#2A2118] border border-transparent"
                          }`}
                        >
                          <SinglePersonaAvatar
                            src={p.avatar_url || undefined}
                            name={p.name}
                            subjectId={subjectId}
                            size={40}
                            shape="circle"
                          />
                          <div className="flex-1 min-w-0">
                            <div className="text-sm font-bold text-[#2A2118] truncate leading-tight">
                              {p.name}
                            </div>
                          </div>
                          {isSelected && (
                            <span className="w-5 h-5 rounded-full bg-[#B45309] text-white flex items-center justify-center shrink-0">
                              <Check size={12} strokeWidth={3} />
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2 text-xs">
                <Globe size={14} className="text-[#8B7862]" />
                <select
                  aria-label="Language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as LanguageCode)}
                  className="border border-[#DDD2BC] rounded-xl px-2.5 py-1.5 bg-[#FFFDF9] text-[#2A2118] font-medium"
                >
                  <option value="en">English</option>
                  <option value="hi">Hindi (हिंदी)</option>
                  <option value="mr">Marathi (मराठी)</option>
                </select>
                <select
                  aria-label="Answer length"
                  value={lengthPref}
                  onChange={(e) => setLengthPref(e.target.value as LengthPreference)}
                  className="border border-[#DDD2BC] rounded-xl px-2.5 py-1.5 bg-[#FFFDF9] text-[#2A2118] font-medium"
                >
                  <option value="short">Short</option>
                  <option value="standard">Balanced</option>
                  <option value="detailed">Detailed</option>
                </select>
              </div>
            </div>

            {/* Message timeline */}
            <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
              {messages.length === 0 ? (
                <div className="max-w-xl mx-auto mt-10 text-center space-y-4">
                  <div className="inline-flex p-4 rounded-3xl bg-[#FEF3C7] border border-[#FCD34D]/60 shadow-xs">
                    <BookOpen className="w-7 h-7 text-[#B45309]" />
                  </div>
                  <h2 className="text-xl font-extrabold text-[#2A2118]">
                    Ask {activePersona?.name || "your Guide"}
                  </h2>
                  <p className="text-sm text-[#6E5F4E] leading-relaxed">
                    {chapter
                      ? `Ask anything from Chapter ${chapter.chapter_number}: ${chapter.title}.`
                      : `Ask any question from ${subject?.name || "this subject"}.`}
                  </p>
                  <div className="flex flex-wrap justify-center gap-2 pt-2">
                    {[
                      chapter ? "What are the main topics in this chapter?" : "What chapters are in this subject?",
                      "Explain this simply with an example",
                      subjectId === "mathematics"
                        ? "Draw a 45-degree and 90-degree angle"
                        : "Give me a quick practice question",
                    ].map((starter) => (
                      <button
                        key={starter}
                        onClick={() => handleSend(starter)}
                        className="px-3.5 py-2 rounded-full text-xs font-semibold bg-[#FFFDF9] hover:bg-[#FEF3C7] text-[#5C4A33] hover:text-[#92400E] border border-[#E7DEC8] hover:border-[#D97706] transition-colors cursor-pointer"
                      >
                        {starter}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((m, idx) => {
                  const assistantPersona =
                    personas.find((p) => p.persona_id === m.speaker_persona_id) || activePersona;
                  return (
                  <div
                    key={m.message_id}
                    className={`flex items-end gap-2.5 ${m.role === "user" ? "justify-end" : "justify-start max-w-3xl"}`}
                  >
                    {m.role === "assistant" && (
                      <SinglePersonaAvatar
                        src={assistantPersona?.avatar_url || undefined}
                        name={assistantPersona?.name || "Guide"}
                        subjectId={subjectId}
                        size={36}
                        shape="circle"
                      />
                    )}
                    <div
                      className={`rounded-2xl px-4 py-3 text-sm ${
                        m.role === "user"
                          ? "bg-[#B45309] text-white max-w-xl shadow-xs"
                          : m.mode === "safety_blocked"
                          ? "bg-[#FFFBEB] border border-[#FCD34D] text-[#451A03] min-w-0 flex-1"
                          : "bg-[#FFFDF9] border border-[#E7DEC8] text-[#2A2118] min-w-0 flex-1 shadow-[0_4px_14px_rgba(92,64,51,0.06)]"
                      }`}
                    >
                      {m.role === "user" ? (
                        <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                      ) : (
                        <div className="space-y-3">
                          <RichMarkdown content={m.content} />
                          {m.mode !== "safety_blocked" && (
                            <div className="flex flex-wrap items-center gap-2 pt-0.5">
                              <SpeakTextButton
                                text={m.content}
                                language={language}
                                personaId={m.speaker_persona_id || activePersona?.persona_id || null}
                                onError={(errMsg) => toast.warning("Voice playback unavailable", errMsg)}
                              />
                            </div>
                          )}
                          {(m.blocks || [])
                            .filter((b) => b.type !== "quiz")
                            .map((b) => (
                              <DiagramBlockRenderer key={b.block_id} block={b} />
                            ))}
                          {m.citations && m.citations.length > 0 && (
                            <div className="pt-2 border-t border-[#EFE6D5] flex flex-wrap gap-1.5">
                              {m.citations.map((cit) => (
                                <button
                                  key={cit.evidence_id}
                                  onClick={() => openCitationPreview(cit.chunk_id)}
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#F3EFE6] border border-[#DFD5C3] text-[11px] font-semibold text-[#5C4A33] hover:bg-[#FEF3C7] hover:border-[#D97706] cursor-pointer transition-colors"
                                >
                                  <FileText size={11} className="text-[#B45309]" />
                                  {cit.chapter_title} {cit.physical_page ? `p.${cit.physical_page}` : ""}
                                </button>
                              ))}
                            </div>
                          )}
                          {m.actions && m.actions.length > 0 && (
                            <div className="flex flex-wrap gap-2 pt-1">
                              {m.actions
                                .filter((act) => act.kind !== "quiz_start" && act.kind !== "story_resume")
                                .map((act) => {
                                if (act.kind === "retry") {
                                  const retryQuestion = String(
                                    act.params?.retry_text ||
                                      (idx > 0 && messages[idx - 1]?.role === "user" ? messages[idx - 1].content : "") ||
                                      ""
                                  ).trim();
                                  return (
                                    <button
                                      key={act.action_id}
                                      onClick={() => retryQuestion && handleSend(retryQuestion)}
                                      disabled={sending || !retryQuestion}
                                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold bg-[#FEF2F2] hover:bg-[#FEE2E2] text-[#991B1B] border border-[#FECACA] transition-colors cursor-pointer disabled:opacity-50"
                                    >
                                      <RotateCcw size={12} />
                                      {act.label || "Retry"}
                                    </button>
                                  );
                                }
                                return (
                                  <button
                                    key={act.action_id}
                                    onClick={() =>
                                      handleSend(
                                        String(act.params?.prompt || act.label),
                                        (act.params?.length_preference as LengthPreference) || undefined
                                      )
                                    }
                                    disabled={effectiveSending || Boolean(quizLock?.locked)}
                                    className="px-3 py-1.5 rounded-full text-xs font-semibold bg-[#FEF3C7]/70 hover:bg-[#FEF3C7] text-[#92400E] border border-[#FCD34D]/80 transition-colors cursor-pointer disabled:opacity-50"
                                  >
                                    {act.label}
                                  </button>
                                );
                              })}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                    {m.role === "user" && (
                      <SinglePersonaAvatar
                        src={getUserAvatarUrl(user?.gender)}
                        name={user?.display_name || "You"}
                        subjectId="user"
                        size={36}
                        shape="circle"
                      />
                    )}
                  </div>
                  );
                })
              )}

              {effectiveSending && (
                <div className="flex items-center gap-2 text-xs font-medium text-[#6E5F4E]">
                  <Loader2 className="w-4 h-4 animate-spin text-[#B45309]" />
                  <span>{activePersona?.name || "Guide"} is writing a reply...</span>
                </div>
              )}

              {errorMsg && (
                <div role="alert" className="flex items-center gap-2 text-xs text-[#991B1B] bg-[#FEF2F2] border border-[#FECACA] rounded-xl px-3 py-2">
                  <AlertTriangle size={15} />
                  <span>{errorMsg}</span>
                </div>
              )}

              <div ref={bottomRef} />
            </div>

            {/* Warm-themed Composer */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend();
              }}
              className="border-t border-[#E7DEC8] p-3 sm:p-4 bg-[#FFFDF9] space-y-2"
            >
              {attachmentNote && (
                <div className="max-w-4xl mx-auto text-xs bg-[#FEF3C7]/70 border border-[#FCD34D] text-[#92400E] rounded-xl px-3 py-1.5 flex items-center justify-between">
                  <span>{attachmentNote}</span>
                  <button
                    type="button"
                    onClick={() => {
                      setAttachmentNote(null);
                      setAttachmentIds([]);
                      setGeneratedMedia(null);
                    }}
                    className="text-[#92400E] font-bold hover:underline cursor-pointer"
                  >
                    Clear
                  </button>
                </div>
              )}
              {generatedMedia?.asset_path && (
                <div className="max-w-4xl mx-auto rounded-2xl border border-[#E7DEC8] bg-[#FAF7F0] p-3 flex items-center gap-3">
                  <div className="w-28 aspect-[4/3] relative rounded-xl overflow-hidden border border-[#E7DEC8] shrink-0">
                    <Image
                      src={generatedMedia.asset_path}
                      alt={generatedMedia.caption || "Educational illustration"}
                      fill
                      unoptimized
                      className="object-cover"
                    />
                  </div>
                  <p className="text-xs font-semibold text-[#2A2118]">
                    {generatedMedia.caption || "Educational Illustration"}
                  </p>
                </div>
              )}

              <div className="flex items-center gap-2 max-w-4xl mx-auto">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/png,image/jpeg,image/webp,application/pdf"
                  className="hidden"
                  onChange={async (e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    const fd = new FormData();
                    fd.append("file", f);
                    if (activeConvId) fd.append("conversation_id", activeConvId);
                    try {
                      const res = await api.request<{ attachment_id: string; extracted_text: string; uncertainty_note: string }>("/api/attachments/upload", {
                        method: "POST",
                        body: fd,
                      });
                      setAttachmentIds((prev) => [...prev, res.attachment_id]);
                      if (res.extracted_text) {
                        setInputText((prev) => `${prev ? prev + "\n" : ""}[Worksheet]: ${res.extracted_text.slice(0, 300)}`);
                        setAttachmentNote(`Attached ${f.name}`);
                      } else {
                        setAttachmentNote(res.uncertainty_note || `Attached ${f.name}`);
                      }
                    } catch (err) {
                      const msg = err instanceof Error ? err.message : "Upload failed.";
                      setErrorMsg(msg);
                      toast.error("Upload failed", msg);
                    } finally {
                      e.target.value = "";
                    }
                  }}
                />
                <button
                  type="button"
                  disabled={Boolean(quizLock?.locked)}
                  onClick={() => fileInputRef.current?.click()}
                  aria-label="Attach worksheet or image"
                  title="Attach worksheet or image"
                  className="min-h-[42px] w-[42px] flex items-center justify-center rounded-xl border border-[#DDD2BC] bg-[#F3EFE6] hover:bg-[#EAE2D2] text-[#5C4A33] cursor-pointer disabled:opacity-50"
                >
                  <Paperclip size={16} />
                </button>
                <VoiceInputButton
                  language={language}
                  onTranscript={(txt) => !quizLock?.locked && setInputText((prev) => (prev ? `${prev} ${txt}` : txt))}
                  onError={(m) => {
                    setErrorMsg(m);
                    toast.warning("Voice input", m);
                  }}
                />
                <button
                  type="button"
                  disabled={Boolean(quizLock?.locked)}
                  title="Create illustration"
                  aria-label="Create illustration"
                  onClick={async () => {
                    const topic = inputText.trim() || chapter?.title || subject?.name || "Lesson concept";
                    try {
                      const job = await api.request<{
                        job_id: string;
                        status: string;
                        error_message?: string;
                        caption?: string;
                        asset_path?: string;
                      }>("/api/media/jobs", {
                        method: "POST",
                        body: JSON.stringify({ job_type: "image_gen", prompt_or_spec: topic, conversation_id: activeConvId || null }),
                      });
                      if (job.status === "completed") {
                        setGeneratedMedia({ job_id: job.job_id, caption: job.caption, asset_path: job.asset_path });
                        setAttachmentNote(`Illustration ready: ${job.caption || topic}`);
                      } else {
                        setGeneratedMedia(null);
                        toast.warning("Illustration unavailable", job.error_message || "Please try again later.");
                      }
                    } catch (err) {
                      const msg = err instanceof Error ? err.message : "Could not generate illustration.";
                      setErrorMsg(msg);
                      toast.error("Illustration failed", msg);
                    }
                  }}
                  className="min-h-[42px] w-[42px] flex items-center justify-center rounded-xl border border-[#DDD2BC] bg-[#F3EFE6] hover:bg-[#EAE2D2] text-[#5C4A33] cursor-pointer disabled:opacity-50"
                >
                  <ImageIcon size={16} />
                </button>
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder={
                    quizLock?.locked
                      ? "Finish your quiz to use chat again"
                      : `Ask ${activePersona?.name || "your guide"} a question...`
                  }
                  disabled={!activePersona || Boolean(quizLock?.locked)}
                  aria-label="Ask your guide"
                  className="min-w-0 min-h-[42px] flex-1 bg-[#FAF7F0] border border-[#DDD2BC] rounded-xl px-4 py-2 text-sm text-[#2A2118] placeholder:text-[#9A8A75] focus:outline-none focus:ring-2 focus:ring-[#B45309]/30 focus:border-[#B45309] disabled:bg-[#F3EFE6] disabled:text-[#9A8A75]"
                />
                <button
                  aria-label="Send"
                  type="submit"
                  disabled={effectiveSending || !activePersona || !inputText.trim() || Boolean(quizLock?.locked)}
                  className="min-h-[42px] px-4 rounded-xl bg-[#B45309] hover:bg-[#92400E] text-white text-sm font-bold flex items-center gap-1.5 disabled:opacity-50 cursor-pointer shadow-xs transition-colors"
                >
                  <Send size={15} />
                  <span className="hidden sm:inline">Send</span>
                </button>
              </div>
            </form>
          </main>
        </div>
      )}

      {/* Citation Reference Modal */}
      {effectivePreviewCitation && (
        <div className="fixed inset-0 z-50 bg-[#2A2118]/50 flex items-center justify-center p-4">
          <div className="bg-[#FFFDF9] rounded-2xl max-w-lg w-full p-5 shadow-xl space-y-3 border border-[#E7DEC8]">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-[#2A2118]">
                {String(effectivePreviewCitation.chapter_title || "Textbook Reference")}
              </h3>
              <button
                type="button"
                aria-label="Close reference"
                onClick={() => setPreviewCitation(null)}
                className="text-[#6E5F4E] hover:text-[#2A2118] cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>
            <div className="text-xs text-[#7D6C58]">
              Page {String(effectivePreviewCitation.physical_page || "?")}
              {effectivePreviewCitation.printed_page ? ` · Book p.${String(effectivePreviewCitation.printed_page)}` : ""}
            </div>
            <div className="bg-[#FAF7F0] border border-[#E7DEC8] rounded-xl p-3.5 text-xs text-[#2A2118] whitespace-pre-wrap max-h-64 overflow-y-auto leading-relaxed">
              {String(effectivePreviewCitation.snippet || "")}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
