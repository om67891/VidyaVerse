"use client";

import { useEffect, useState, useRef } from "react";
import {
  BookOpen,
  Compass,
  ArrowLeft,
  Send,
  RotateCcw,
  Volume2,
  VolumeX,
  Scroll,
  X,
  Check,
  ChevronRight,
  Award,
  Sparkles,
  FileText,
  MessageSquare,
  Plus,
  Trash2,
  ExternalLink,
  Lock,
} from "lucide-react";
import { api } from "@/lib/api";
import { chatStorage, type SavedConversation } from "@/lib/chatStorage";
import type { HistorySessionState, LessonNode, HistoryChatMessage, HistorySourceRef } from "@/types";

function getPersonaBadge(persona?: string) {
  switch (persona) {
    case "JIJAMATA":
      return { label: "General Tutor", color: "bg-blue-500/10 text-blue-700 dark:text-blue-400 border-blue-500/30" };
    case "SHAHAJI":
      return { label: "Historical Context", color: "bg-purple-500/10 text-purple-700 dark:text-purple-400 border-purple-500/30" };
    case "TANAJI":
      return { label: "Hero of Sinhagad", color: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/30" };
    case "SHIVAJI":
    default:
      return { label: "Leader of Swaraj", color: "bg-amber-500/10 text-amber-700 dark:text-amber-400 border-amber-500/30" };
  }
}

function getPersonaAvatar(persona?: string) {
  switch (persona) {
    case "JIJAMATA":
      return "/avatars/history/jijamata.svg";
    case "SHAHAJI":
      return "/avatars/history/shahaji_raje.svg";
    case "TANAJI":
      return "/avatars/history/tanaji_malusare.svg";
    case "SHIVAJI":
    default:
      return "/avatars/history/shivaji_maharaj.svg";
  }
}

function getPersonaName(persona?: string, customName?: string) {
  if (customName) return customName;
  switch (persona) {
    case "JIJAMATA":
      return "Rajmata Jijabai (Jijamata)";
    case "SHAHAJI":
      return "Shahaji Raje Bhosale";
    case "TANAJI":
      return "Subhedar Tanaji Malusare";
    case "SHIVAJI":
    default:
      return "Chhatrapati Shivaji Maharaj";
  }
}

export default function HistoryChatbotApp() {
  const [session, setSession] = useState<HistorySessionState | null>(null);
  const [loading, setLoading] = useState(false);
  const [inputMessage, setInputMessage] = useState("");
  const [curriculumMap, setCurriculumMap] = useState<LessonNode[]>([]);
  const [showMapModal, setShowMapModal] = useState(false);
  const [showHistoryDrawer, setShowHistoryDrawer] = useState(false);
  const [historyConversations, setHistoryConversations] = useState<SavedConversation[]>([]);
  const [selectedQuizOption, setSelectedQuizOption] = useState<number | null>(null);
  const [previewCitation, setPreviewCitation] = useState<HistorySourceRef | null>(null);
  const [speakingMsgId, setSpeakingMsgId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Initialize or resume session
  useEffect(() => {
    async function init() {
      try {
        const savedSessionId = localStorage.getItem("history_session_id");
        const res = await api.startHistorySession(savedSessionId || undefined);
        setSession(res);
        localStorage.setItem("history_session_id", res.session_id);
        setHistoryConversations(chatStorage.getScopedConversations("subject", "history"));


        const mapData = await api.getHistoryMap();
        setCurriculumMap(mapData);
      } catch (err) {
        console.error("Failed to initialize History session:", err);
        setErrorMsg("Unable to connect to the History backend. Make sure the backend server is running.");
      }
    }
    init();
  }, []);

  // Auto-scroll when messages update
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [session?.messages, loading]);

  // Adjust textarea height dynamically
  const handleTextareaChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputMessage(e.target.value);
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 120)}px`;
    }
  };

  // Text-to-speech reading
  const toggleSpeech = (msgId: string, text: string) => {
    if (!window.speechSynthesis) return;

    if (speakingMsgId === msgId) {
      window.speechSynthesis.cancel();
      setSpeakingMsgId(null);
    } else {
      window.speechSynthesis.cancel();
      const cleanText = text
        .replace(/\*\*/g, "")
        .replace(/#/g, "")
        .replace(/\[.*?\]/g, "");

      const utterance = new SpeechSynthesisUtterance(cleanText);
      utterance.rate = 0.95;
      utterance.pitch = 1.0;
      utterance.onend = () => setSpeakingMsgId(null);
      utterance.onerror = () => setSpeakingMsgId(null);
      window.speechSynthesis.speak(utterance);
      setSpeakingMsgId(msgId);
    }
  };

  // Clickable choice in conversation
  const handleChoice = async (choiceId: string) => {
    if (!session || loading) return;
    setLoading(true);
    setErrorMsg(null);
    setSelectedQuizOption(null);

    try {
      const updated = await api.historyAction({
        session_id: session.session_id,
        action_type: "choice",
        choice_id: choiceId,
      });
      setSession(updated);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to process choice");
    } finally {
      setLoading(false);
    }
  };

  // Quiz submission in conversation
  const handleQuizAnswer = async () => {
    if (!session || loading || selectedQuizOption === null) return;
    setLoading(true);
    setErrorMsg(null);

    try {
      const updated = await api.historyAction({
        session_id: session.session_id,
        action_type: "quiz_answer",
        selected_index: selectedQuizOption,
      });
      setSession(updated);
      setSelectedQuizOption(null);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to submit quiz answer");
    } finally {
      setLoading(false);
    }
  };

  // Send custom question from composer
  const handleSend = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!session || !inputMessage.trim() || loading) return;

    const q = inputMessage.trim();
    setInputMessage("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }

    setLoading(true);
    setErrorMsg(null);

    try {
      const updated = await api.historyAsk({
        session_id: session.session_id,
        question: q,
      });
      setSession(updated);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to answer custom question");
    } finally {
      setLoading(false);
    }
  };

  // Return to ongoing lesson after custom question
  const handleReturnToLesson = async () => {
    if (!session || loading) return;
    setLoading(true);
    setErrorMsg(null);

    try {
      const updated = await api.historyAction({
        session_id: session.session_id,
        action_type: "return_to_lesson",
      });
      setSession(updated);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to return to story");
    } finally {
      setLoading(false);
    }
  };

  // Jump to specific lesson from map
  const handleSelectLesson = async (lessonId: string) => {
    if (!session || loading) return;
    setLoading(true);
    setErrorMsg(null);
    setShowMapModal(false);

    try {
      const updated = await api.historyAction({
        session_id: session.session_id,
        action_type: "select_lesson",
        lesson_id: lessonId,
      });
      setSession(updated);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to switch lesson");
    } finally {
      setLoading(false);
    }
  };

  // Conversation persistence synchronization
  useEffect(() => {
    if (session && session.messages.length > 1) {
      const activeGuideName = getPersonaName(session.persona, session.persona_name);
      chatStorage.saveConversation({
        id: session.session_id,
        scopeType: "subject",
        scopeId: "history",
        subjectId: "history",
        title: `History: Lesson ${session.lesson_number} - ${session.lesson_title}`,
        personaId: (session.persona || "jijamata").toLowerCase(),
        personaName: activeGuideName,
        personaAvatar: getPersonaAvatar(session.persona),
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
        messages: session.messages.map((m) => ({
          id: m.id,
          role: m.role as "user" | "assistant",
          content: m.content,
          timestamp: new Date(),
          sources: m.citations?.map((c) => ({
            chapter_title: c.lesson_title,
            pdf_filename: c.source,
            page_number: c.pdf_page,
            book_page: c.book_page,
            snippet: c.snippet,
          })),
          recommended_actions: m.choices?.map((c) => ({
            action_id: c.id,
            label: c.label,
            prompt: c.label,
            action_type: c.type,
          })),
        })),
      });
      setHistoryConversations(chatStorage.getScopedConversations("subject", "history"));
    }
  }, [session?.messages]);

  const handleStartNewHistoryChat = () => {
    const newSessionId = `hist_${Date.now()}`;
    localStorage.setItem("history_session_id", newSessionId);
    setShowHistoryDrawer(false);
    api.startHistorySession(newSessionId).then((res) => {
      setSession(res);
      setHistoryConversations(chatStorage.getScopedConversations("subject", "history"));
    });
  };

  const handleSelectSavedSession = (conv: SavedConversation) => {
    localStorage.setItem("history_session_id", conv.id);
    setShowHistoryDrawer(false);
    api.startHistorySession(conv.id).then((res) => {
      setSession(res);
    });
  };

  const handleDeleteSavedSession = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (confirm("Delete this saved conversation?")) {
      chatStorage.deleteConversation(id);
      setHistoryConversations(chatStorage.getScopedConversations("subject", "history"));
    }
  };

  // Restart session with confirmation
  const handleRestart = async () => {
    if (!session || loading) return;
    if (confirm("Restart the History learning journey from Lesson 1?")) {
      handleSelectLesson("HIST_L01");
    }
  };

  const messages: HistoryChatMessage[] = session?.messages || [];
  const latestMessageId = messages.length > 0 ? messages[messages.length - 1].id : null;

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-[var(--bg-primary)] text-[var(--text-primary)]">
      {/* ── Compact Sticky Header ── */}
      <header className="sticky top-0 z-30 bg-[var(--bg-secondary)]/95 backdrop-blur-md border-b border-[var(--border)] px-4 py-3 sm:px-6 shrink-0 shadow-xs">
        <div className="max-w-5xl mx-auto flex items-center justify-between gap-3">
          {/* Back & Brand & Subject Badge */}
          <div className="flex items-center gap-3 min-w-0">
            <a
              href="/subjects/history"
              className="p-2 rounded-xl text-[var(--text-muted)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)] transition-colors shrink-0"
              title="Back to History Curriculum"
            >
              <ArrowLeft className="w-4 h-4" />
            </a>

            <div className="w-9 h-9 rounded-xl bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20 flex items-center justify-center font-bold text-sm shadow-xs shrink-0">
              <BookOpen className="w-5 h-5" />
            </div>

            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-sm font-bold text-[var(--text-primary)] tracking-tight">
                  Shivachhatrapati
                </span>
                <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/30">
                  Class 4 History
                </span>
              </div>
              {session && (
                <div className="text-[12px] text-[var(--text-secondary)] font-medium truncate mt-0.5">
                  Lesson {session.lesson_number} of {session.total_lessons}: <span className="font-semibold text-[var(--text-primary)]">{session.lesson_title}</span>
                </div>
              )}
            </div>
          </div>

          {/* Active Guide Card */}
          {session && (
            <div className="hidden lg:flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-[var(--bg-card)] border border-[var(--border)] shadow-xs">
              <div className="w-7 h-7 rounded-full overflow-hidden border border-amber-500/30 shrink-0">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={getPersonaAvatar(session.persona)}
                  alt={getPersonaName(session.persona, session.persona_name)}
                  className="w-full h-full object-cover"
                />
              </div>
              <div className="text-left">
                <div className="text-xs font-bold text-[var(--text-primary)] leading-tight">
                  {getPersonaName(session.persona, session.persona_name)}
                </div>
                <div className="text-[10px] text-[var(--text-muted)] font-medium">
                  {getPersonaBadge(session.persona).label}
                </div>
              </div>
            </div>
          )}

          {/* Right Controls: Chat History, Progress, Curriculum Map, Reset */}
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={() => setShowHistoryDrawer(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-hover)] transition-colors shadow-xs"
              title="Open Chat History"
            >
              <MessageSquare className="w-3.5 h-3.5 text-amber-600" />
              <span className="hidden sm:inline">Chat History</span>
              {historyConversations.length > 0 && (
                <span className="px-1.5 py-0.2 rounded-full bg-amber-500/20 text-amber-700 dark:text-amber-300 text-[10px] font-bold">
                  {historyConversations.length}
                </span>
              )}
            </button>

            {session && (
              <div className="hidden sm:flex items-center gap-2 mr-1">
                <div className="w-20 bg-[var(--border)] h-2 rounded-full overflow-hidden">
                  <div
                    className="bg-amber-600 h-full rounded-full transition-all duration-500"
                    style={{ width: `${Math.max(session.progress_percentage, 5)}%` }}
                  />
                </div>
                <span className="text-[11px] font-semibold text-[var(--text-muted)]">
                  {session.completed_lessons.length}/{session.total_lessons}
                </span>
              </div>
            )}

            <button
              onClick={() => setShowMapModal(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-hover)] transition-colors shadow-xs"
              title="Open 18-Lesson Curriculum Map"
            >
              <Compass className="w-3.5 h-3.5 text-amber-600" />
              <span className="hidden md:inline">Map</span>
            </button>

            <button
              onClick={handleRestart}
              className="p-1.5 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] text-[var(--text-muted)] hover:text-red-600 hover:bg-[var(--bg-hover)] transition-colors shadow-xs"
              title="Restart from Lesson 1"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* ── Scrollable Conversation Timeline ── */}
      <main className="flex-1 overflow-y-auto px-3 sm:px-6 py-6">
        <div className="max-w-3xl mx-auto space-y-6">
          {errorMsg && (
            <div className="p-3.5 rounded-xl bg-red-500/10 border border-red-500/30 text-red-600 text-xs flex items-center justify-between shadow-xs">
              <span>{errorMsg}</span>
              <button onClick={() => setErrorMsg(null)} className="font-bold underline ml-2">
                Dismiss
              </button>
            </div>
          )}

          {/* ── Sticky Return-to-Lesson Banner ── */}
          {session?.can_resume_lesson && (
            <div className="sticky top-0 z-20 bg-amber-500/15 border border-amber-500/40 backdrop-blur-md rounded-2xl p-3.5 flex items-center justify-between gap-3 text-xs shadow-sm mb-4 animate-in slide-in-from-top-2 duration-200">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="w-7 h-7 rounded-lg bg-amber-500/20 text-amber-700 dark:text-amber-300 flex items-center justify-center shrink-0">
                  <Sparkles className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <p className="font-bold text-[var(--text-primary)] truncate">Custom inquiry active</p>
                  <p className="text-[11px] text-[var(--text-secondary)] truncate">
                    Ready to resume Lesson {session.lesson_number}: <strong>{session.lesson_title}</strong>?
                  </p>
                </div>
              </div>
              <button
                onClick={handleReturnToLesson}
                className="px-3.5 py-1.5 rounded-xl bg-amber-600 hover:bg-amber-500 text-white font-bold text-xs shadow-xs transition-colors flex items-center gap-1.5 shrink-0"
              >
                <span>Resume Lesson</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Conversation History */}
          {messages.map((msg, index) => {
            const isAssistant = msg.role === "assistant";
            const badge = getPersonaBadge(msg.persona);
            const avatarUrl = msg.persona_avatar || getPersonaAvatar(msg.persona);
            const personaDisplayName = getPersonaName(msg.persona, msg.persona_name);
            const isLatest = msg.id === latestMessageId;

            return (
              <div
                key={msg.id || index}
                className={`flex flex-col ${isAssistant ? "items-start" : "items-end"} animate-in fade-in duration-200`}
              >
                {/* Message Header (for assistant) */}
                {isAssistant && (
                  <div className="flex items-center gap-2 mb-2 pl-1">
                    <div
                      className="w-8 h-8 rounded-full overflow-hidden border border-amber-500/40 bg-[var(--bg-card)] flex items-center justify-center shrink-0 shadow-xs"
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={avatarUrl}
                        alt={personaDisplayName}
                        className="w-full h-full object-cover"
                        onError={(e) => {
                          (e.target as HTMLElement).style.display = "none";
                        }}
                      />
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-[var(--text-primary)]">
                        {personaDisplayName}
                      </span>
                      <span className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full border ${badge.color}`}>
                        {badge.label}
                      </span>
                      {msg.timestamp && (
                        <span className="text-[10px] text-[var(--text-muted)] ml-1">
                          {msg.timestamp}
                        </span>
                      )}
                    </div>
                  </div>
                )}


                {/* Message Bubble */}
                <div
                  className={`relative max-w-[92%] sm:max-w-[85%] rounded-2xl px-4 py-3.5 text-sm leading-relaxed ${
                    isAssistant
                      ? "bg-[var(--bg-card)] text-[var(--text-primary)] border border-[var(--border)] shadow-xs"
                      : "bg-[var(--accent)] text-white shadow-xs rounded-tr-xs"
                  }`}
                >
                  {/* Lesson Illustration Banner */}
                  {isAssistant && index === 0 && session?.current_lesson_id && (
                    (() => {
                      const LESSON_ILLUSTRATIONS: Record<string, { url: string; title: string; caption: string }> = {
                        HIST_L01: {
                          url: "/illustrations/history/saints_pandharpur.svg",
                          title: "Pilgrimage to Pandharpur & The Saints",
                          caption: "Devotees uniting at Pandharpur in love and equality"
                        },
                        HIST_L02: {
                          url: "/illustrations/history/saints_pandharpur.svg",
                          title: "Pilgrimage to Pandharpur & The Saints",
                          caption: "Devotees uniting at Pandharpur in love and equality"
                        },
                        HIST_L04: {
                          url: "/illustrations/history/shivneri_fort.svg",
                          title: "Fort Shivneri near Junnar",
                          caption: "The historic birthplace of Chhatrapati Shivaji Maharaj"
                        },
                        HIST_L08: {
                          url: "/illustrations/history/pratapgad_fort.svg",
                          title: "Fort Pratapgad & The Sahyadri Hills",
                          caption: "The mountain stronghold where Afzalkhan was defeated"
                        },
                        HIST_L09: {
                          url: "/illustrations/history/pratapgad_fort.svg",
                          title: "Fort Pratapgad & The Sahyadri Hills",
                          caption: "The mountain stronghold where Afzalkhan was defeated"
                        },
                        HIST_L14: {
                          url: "/illustrations/history/sindhudurg_fort.svg",
                          title: "Sea Fort of Sindhudurg (Malvan)",
                          caption: "Shivaji Maharaj's naval bastion in the Arabian Sea"
                        },
                        HIST_L17: {
                          url: "/illustrations/history/sindhudurg_fort.svg",
                          title: "Sea Fort of Sindhudurg (Malvan)",
                          caption: "Shivaji Maharaj's naval bastion in the Arabian Sea"
                        },
                      };
                      const ill = LESSON_ILLUSTRATIONS[session.current_lesson_id];
                      if (!ill) return null;
                      return (
                        <div className="mb-3 rounded-xl overflow-hidden border border-[var(--border)] bg-[var(--bg-inset)] shadow-2xs">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={ill.url}
                            alt={ill.title}
                            className="w-full h-36 sm:h-44 object-cover"
                          />
                          <div className="p-2 sm:px-3 sm:py-1.5 flex items-center justify-between text-[11px] text-[var(--text-muted)] border-t border-[var(--border)] bg-[var(--bg-card)]">
                            <span className="font-semibold text-[var(--text-primary)]">🏛️ {ill.title}</span>
                            <span className="hidden sm:inline">{ill.caption}</span>
                          </div>
                        </div>
                      );
                    })()
                  )}

                  {/* Message Content */}
                  <div className="whitespace-pre-line text-inherit leading-relaxed">
                    {msg.content}
                  </div>

                  {/* Adaptive Format: Key Highlights */}
                  {isAssistant && msg.highlights && msg.highlights.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {msg.highlights.map((h, hIdx) => (
                        <span
                          key={hIdx}
                          className="inline-flex items-center text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/30"
                        >
                          ⭐ {h}
                        </span>
                      ))}
                    </div>
                  )}

                  {/* Adaptive Format: Historical Figure Profile */}
                  {isAssistant && msg.figure_profile && (
                    <div className="mt-3 p-3.5 rounded-xl border border-amber-500/30 bg-amber-50/50 dark:bg-amber-950/20 text-[var(--text-primary)] shadow-2xs">
                      <div className="flex items-center justify-between mb-1.5">
                        <div className="flex items-center gap-1.5">
                          <Award className="w-4 h-4 text-amber-600" />
                          <span className="font-bold text-sm text-amber-800 dark:text-amber-300">{msg.figure_profile.name}</span>
                        </div>
                        {msg.figure_profile.place && (
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/30">
                            📍 {msg.figure_profile.place}
                          </span>
                        )}
                      </div>
                      {msg.figure_profile.title && (
                        <div className="text-xs font-semibold text-amber-700 dark:text-amber-400 mb-1">
                          {msg.figure_profile.title}
                        </div>
                      )}
                      <p className="text-xs text-[var(--text-secondary)] mb-2 leading-relaxed">
                        <strong>Contribution:</strong> {msg.figure_profile.contribution}
                      </p>
                      {msg.figure_profile.key_teachings && msg.figure_profile.key_teachings.length > 0 && (
                        <div className="pt-2 border-t border-amber-500/20 text-xs">
                          <span className="font-bold text-amber-800 dark:text-amber-300 block mb-1">Key Teachings:</span>
                          <ul className="list-disc list-inside space-y-0.5 text-[var(--text-secondary)]">
                            {msg.figure_profile.key_teachings.map((t, tIdx) => (
                              <li key={tIdx}>{t}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Adaptive Format: Chronological Sequence / Timeline */}
                  {isAssistant && msg.timeline_events && msg.timeline_events.length > 0 && (
                    <div className="mt-3 p-3.5 rounded-xl border border-[var(--border)] bg-[var(--bg-inset)] shadow-2xs">
                      <div className="text-xs font-bold text-[var(--text-secondary)] uppercase tracking-wider mb-2.5 flex items-center gap-1.5">
                        <span>⏳ Chronological Sequence:</span>
                      </div>
                      <div className="space-y-2.5">
                        {msg.timeline_events.map((evt, eIdx) => (
                          <div key={eIdx} className="flex items-start gap-2.5">
                            <div className="w-5 h-5 rounded-full bg-amber-600 text-white flex items-center justify-center text-[10px] font-bold shrink-0 mt-0.5">
                              {evt.step}
                            </div>
                            <div className="text-xs text-[var(--text-primary)]">
                              <strong className="block font-semibold">{evt.title}</strong>
                              <span className="text-[var(--text-secondary)]">{evt.description}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Adaptive Format: Cause and Effect Card */}
                  {isAssistant && msg.cause_effect && (
                    <div className="mt-3 p-3.5 rounded-xl border border-amber-500/30 bg-amber-50/40 dark:bg-amber-950/20 space-y-2 text-xs shadow-2xs">
                      <div className="font-bold text-amber-800 dark:text-amber-300 uppercase text-[11px] tracking-wider mb-1">
                        ⚡ Cause &amp; Effect Breakdown
                      </div>
                      <div className="p-2.5 rounded-lg bg-[var(--bg-card)] border border-amber-500/20">
                        <strong className="text-amber-700 dark:text-amber-400 block text-[11px]">The Cause:</strong>
                        <span className="text-[var(--text-secondary)]">{msg.cause_effect.cause}</span>
                      </div>
                      <div className="p-2.5 rounded-lg bg-[var(--bg-card)] border border-amber-500/20">
                        <strong className="text-amber-700 dark:text-amber-400 block text-[11px]">Historical Turning Point:</strong>
                        <span className="text-[var(--text-secondary)]">{msg.cause_effect.event}</span>
                      </div>
                      <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                        <strong className="text-emerald-700 dark:text-emerald-400 block text-[11px]">Lasting Significance:</strong>
                        <span className="text-[var(--text-secondary)]">{msg.cause_effect.significance}</span>
                      </div>
                    </div>
                  )}

                  {/* Adaptive Format: Comparison Card */}
                  {isAssistant && msg.comparison && (
                    <div className="mt-3 rounded-xl border border-[var(--border)] overflow-hidden bg-[var(--bg-card)] text-xs shadow-2xs">
                      <div className="grid grid-cols-3 bg-[var(--bg-inset)] p-2 font-bold text-[var(--text-secondary)] border-b border-[var(--border)] text-[11px]">
                        <div>Aspect</div>
                        <div>{msg.comparison.labelA}</div>
                        <div>{msg.comparison.labelB}</div>
                      </div>
                      {msg.comparison.rows.map((row, rIdx) => (
                        <div key={rIdx} className="grid grid-cols-3 p-2 border-b border-[var(--border)] last:border-0 hover:bg-[var(--bg-hover)]">
                          <div className="font-semibold text-[var(--text-muted)]">{row.feature}</div>
                          <div className="text-[var(--text-primary)] pr-1">{row.itemA}</div>
                          <div className="text-[var(--text-primary)]">{row.itemB}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Adaptive Format: Recap Points */}
                  {isAssistant && msg.recap_points && msg.recap_points.length > 0 && (
                    <div className="mt-3 p-3.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 shadow-2xs">
                      <div className="text-xs font-bold text-emerald-700 dark:text-emerald-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                        <Check className="w-3.5 h-3.5 text-emerald-600" />
                        <span>Lesson Takeaways &amp; Key Learnings:</span>
                      </div>
                      <ul className="space-y-1 text-xs text-[var(--text-secondary)]">
                        {msg.recap_points.map((pt, pIdx) => (
                          <li key={pIdx} className="flex items-start gap-1.5">
                            <span className="font-bold text-emerald-600">•</span>
                            <span>{pt}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Audio Listen action for Assistant */}
                  {isAssistant && (
                    <div className="mt-2.5 pt-2 border-t border-[var(--border)] flex items-center justify-between text-xs text-[var(--text-muted)]">
                      <button
                        onClick={() => toggleSpeech(msg.id, msg.content)}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--text-muted)] hover:text-amber-600 transition-colors"
                        title={speakingMsgId === msg.id ? "Mute reading" : "Read message aloud"}
                      >
                        {speakingMsgId === msg.id ? (
                          <>
                            <VolumeX className="w-3.5 h-3.5 text-amber-600" />
                            <span className="text-amber-600 font-semibold">Mute</span>
                          </>
                        ) : (
                          <>
                            <Volume2 className="w-3.5 h-3.5" />
                            <span>Listen</span>
                          </>
                        )}
                      </button>

                      {msg.can_resume && isLatest && (
                        <button
                          onClick={handleReturnToLesson}
                          className="inline-flex items-center gap-1 text-[11px] font-semibold text-amber-600 hover:underline"
                        >
                          <ArrowLeft className="w-3 h-3" />
                          <span>Return to Story</span>
                        </button>
                      )}
                    </div>
                  )}

                  {/* Inline Quiz Check */}
                  {isAssistant && msg.quiz && (
                    <div className="mt-3.5 p-3.5 rounded-xl border border-amber-500/30 bg-[var(--bg-inset)]">
                      <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-amber-700 dark:text-amber-400 mb-2">
                        <span>🎯 Knowledge Challenge</span>
                      </div>
                      <p className="font-bold text-xs sm:text-sm text-[var(--text-primary)] mb-3">
                        {msg.quiz.question}
                      </p>
                      <div className="space-y-2 mb-3">
                        {msg.quiz.options.map((opt, optIdx) => (
                          <button
                            key={optIdx}
                            onClick={() => setSelectedQuizOption(optIdx)}
                            disabled={loading || (msg.quiz_passed !== undefined && msg.quiz_passed !== null)}
                            className={`w-full text-left p-2.5 rounded-xl border text-xs sm:text-sm font-medium transition-colors ${
                              selectedQuizOption === optIdx
                                ? "border-amber-500 bg-amber-500/10 text-amber-800 dark:text-amber-300 font-semibold"
                                : "border-[var(--border)] bg-[var(--bg-card)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
                            }`}
                          >
                            <span className="font-bold mr-2 text-[var(--text-muted)]">
                              {String.fromCharCode(65 + optIdx)}.
                            </span>
                            {opt}
                          </button>
                        ))}
                      </div>

                      {/* Quiz Feedback Result */}
                      {msg.quiz_feedback && (
                        <div
                          className={`mt-2.5 p-2.5 rounded-xl border text-xs font-medium ${
                            msg.quiz_passed
                              ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-400"
                              : "bg-amber-500/10 border-amber-500/30 text-amber-800 dark:text-amber-300"
                          }`}
                        >
                          <div className="font-bold mb-0.5">
                            {msg.quiz_passed ? "✅ Splendid Answer!" : "💡 Learning Insight:"}
                          </div>
                          {msg.quiz_feedback}
                        </div>
                      )}

                      {/* Submit Quiz button if not yet answered */}
                      {!msg.quiz_feedback && isLatest && (
                        <div className="flex items-center justify-between pt-1">
                          <button
                            onClick={() => handleChoice("story")}
                            className="text-[11px] text-[var(--text-muted)] hover:underline"
                          >
                            Skip &amp; continue
                          </button>
                          <button
                            onClick={handleQuizAnswer}
                            disabled={selectedQuizOption === null || loading}
                            className="px-4 py-1.5 rounded-xl bg-amber-600 text-white text-xs font-bold hover:bg-amber-700 disabled:opacity-50 transition-colors shadow-xs"
                          >
                            Submit Answer
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Deduplicated Textbook Sources Chips with Citation Preview */}
                  {isAssistant && msg.citations && msg.citations.length > 0 && (
                    <div className="mt-3 pt-2.5 border-t border-[var(--border)]">
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-[var(--text-muted)] uppercase tracking-wider mb-2">
                        <Scroll className="w-3.5 h-3.5 text-amber-600" />
                        <span>Verified Textbook Evidence (Click to Preview):</span>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {msg.citations.map((c, cIdx) => (
                          <button
                            key={cIdx}
                            onClick={() => setPreviewCitation(c)}
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-[var(--border)] bg-[var(--bg-inset)] hover:bg-amber-500/10 hover:border-amber-500/40 text-[11px] font-medium text-[var(--text-primary)] transition-colors cursor-pointer shadow-2xs"
                            title="Click to preview textbook passage"
                          >
                            <span>📖 {c.lesson_title}</span>
                            <span className="text-amber-600 font-bold">
                              (P. {c.pdf_page})
                            </span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* Clickable Choice Actions embedded directly under the latest assistant message */}
                {isAssistant && isLatest && msg.choices && msg.choices.length > 0 && !loading && (
                  <div className="mt-3 pl-1 w-full max-w-[92%] sm:max-w-[85%]">
                    <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--text-muted)] mb-2 flex items-center gap-1">
                      <Sparkles className="w-3 h-3 text-amber-600" />
                      <span>Suggested next steps (click to explore):</span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {msg.choices.map((choice) => (
                        <button
                          key={choice.id}
                          onClick={() => handleChoice(choice.id)}
                          className="text-xs py-2 px-3 rounded-xl flex items-center gap-1.5 bg-[var(--bg-card)] hover:bg-amber-500/10 border border-[var(--border)] hover:border-amber-500/50 text-[var(--text-primary)] transition-all shadow-xs hover:scale-101"
                        >
                          <span className="font-medium">{choice.label}</span>
                          <ChevronRight className="w-3 h-3 text-[var(--text-muted)]" />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {/* Loading Indicator */}
          {loading && (
            <div className="flex items-center gap-2.5 text-xs text-[var(--text-muted)] pl-2 py-2">
              <div
                className="w-7 h-7 rounded-full overflow-hidden border border-amber-500/40 bg-[var(--bg-card)] flex items-center justify-center shrink-0"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={session?.persona_avatar || "/avatars/history/jijamata.svg"}
                  alt="Avatar"
                  className="w-full h-full object-cover"
                />
              </div>
              <div className="flex items-center gap-2 bg-[var(--bg-card)] px-3.5 py-2 rounded-xl border border-[var(--border)] shadow-xs">
                <div className="dot-pulse">
                  <span style={{ background: "#D97706" }} />
                  <span style={{ background: "#D97706" }} />
                  <span style={{ background: "#D97706" }} />
                </div>
                <span className="animate-pulse font-medium">Unfolding history from textbook...</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </main>

      {/* ── Sticky Bottom Composer ── */}
      <footer className="sticky bottom-0 z-30 bg-[var(--bg-secondary)]/95 backdrop-blur-md border-t border-[var(--border)] px-3 sm:px-6 py-3.5 shrink-0 shadow-lg">
        <div className="max-w-3xl mx-auto flex flex-col gap-2">
          {session?.can_resume_lesson && (
            <div className="flex items-center justify-between pb-1">
              <span className="text-[11px] text-[var(--text-muted)]">
                Currently answering a custom question.
              </span>
              <button
                onClick={handleReturnToLesson}
                disabled={loading}
                className="text-[11px] font-bold text-amber-600 hover:underline flex items-center gap-1"
              >
                <ArrowLeft className="w-3 h-3" />
                <span>Return to Ongoing Story</span>
              </button>
            </div>
          )}

          <form onSubmit={handleSend} className="relative flex items-end gap-2">
            <div className="relative flex-1">
              <textarea
                ref={textareaRef}
                value={inputMessage}
                onChange={handleTextareaChange}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                rows={1}
                placeholder="Ask anything about this topic or the textbook... (e.g., 'How was Swaraj established?')"
                className="w-full resize-none max-h-32 px-4 py-2.5 pr-10 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] text-sm text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none focus:ring-2 focus:ring-amber-500/30 focus:border-amber-500 shadow-xs"
                disabled={loading}
              />
              <button
                type="submit"
                disabled={!inputMessage.trim() || loading}
                className="absolute right-2.5 bottom-2.5 p-1.5 rounded-lg bg-amber-600 text-white disabled:opacity-30 disabled:cursor-not-allowed hover:bg-amber-700 transition-colors shadow-xs"
                title="Send message (Enter)"
              >
                <Send className="w-3.5 h-3.5" />
              </button>
            </div>
          </form>

          <div className="flex items-center justify-between text-[10px] text-[var(--text-muted)] px-1">
            <span>Press Enter to send, Shift+Enter for new line</span>
            <span>Grounded in Maharashtra State Board Class 4 History textbook</span>
          </div>
        </div>
      </footer>

      {/* ── Curriculum Map Drawer / Modal ── */}
      {showMapModal && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="w-full max-w-2xl max-h-[85vh] flex flex-col bg-[var(--bg-card)] border border-[var(--border)] rounded-2xl shadow-xl overflow-hidden animate-in zoom-in-95 duration-200">
            {/* Modal Header */}
            <div className="p-4 border-b border-[var(--border)] flex items-center justify-between bg-[var(--bg-secondary)]">
              <div className="flex items-center gap-2.5">
                <Compass className="w-5 h-5 text-amber-600" />
                <div>
                  <h3 className="text-sm font-bold text-[var(--text-primary)]">
                    History Curriculum Roadmap
                  </h3>
                  <p className="text-[11px] text-[var(--text-muted)]">
                    All 18 lessons from &ldquo;Shivachhatrapati&rdquo; textbook
                  </p>
                </div>
              </div>
              <button
                onClick={() => setShowMapModal(false)}
                className="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-[var(--text-muted)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Lessons List */}
            <div className="p-4 overflow-y-auto space-y-2 flex-1">
              {curriculumMap.map((node) => {
                const isCurrent = session?.current_lesson_id === node.id;
                const isCompleted = session?.completed_lessons.includes(node.id);

                return (
                  <div
                    key={node.id}
                    onClick={() => handleSelectLesson(node.id)}
                    className={`p-3 rounded-xl border transition-all cursor-pointer flex items-center justify-between ${
                      isCurrent
                        ? "border-amber-500 bg-amber-500/10 shadow-xs"
                        : "border-[var(--border)] bg-[var(--bg-card)] hover:bg-[var(--bg-hover)]"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <div
                        className={`w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-bold shrink-0 ${
                          isCompleted
                            ? "bg-emerald-600 text-white"
                            : isCurrent
                            ? "bg-amber-600 text-white"
                            : "bg-[var(--border)] text-[var(--text-muted)]"
                        }`}
                      >
                        {isCompleted ? <Check className="w-3.5 h-3.5" /> : node.lesson_number}
                      </div>

                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <h4 className="text-xs font-bold text-[var(--text-primary)] truncate">
                            {node.title}
                          </h4>
                          {node.persona === "SHIVAJI" && (
                            <span className="text-[9px] uppercase font-bold text-amber-700 dark:text-amber-400 bg-amber-500/10 px-1.5 py-0.2 rounded border border-amber-500/30">
                              Shivaji
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] text-[var(--text-muted)] line-clamp-1 mt-0.5">
                          {node.summary}
                        </p>
                      </div>
                    </div>

                    <div className="text-right text-[11px] text-[var(--text-muted)] shrink-0 ml-2">
                      <span>PDF P.{node.pdf_pages[0]}&ndash;{node.pdf_pages[1]}</span>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Modal Footer */}
            <div className="p-3 border-t border-[var(--border)] bg-[var(--bg-secondary)] text-right">
              <button
                onClick={() => setShowMapModal(false)}
                className="px-4 py-1.5 rounded-xl border border-[var(--border)] text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
              >
                Close Roadmap
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Dedicated Citation Preview Modal ── */}
      {previewCitation && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-[var(--bg-card)] border border-[var(--border)] rounded-2xl max-w-lg w-full p-5 shadow-xl animate-in zoom-in-95 duration-200">
            <div className="flex items-center justify-between pb-3 border-b border-[var(--border)]">
              <div className="flex items-center gap-2.5">
                <BookOpen className="w-5 h-5 text-amber-600" />
                <div>
                  <h4 className="text-sm font-bold text-[var(--text-primary)]">Textbook Evidence Preview</h4>
                  <p className="text-[11px] text-[var(--text-muted)]">Maharashtra State Board Class 4 History</p>
                </div>
              </div>
              <button
                onClick={() => setPreviewCitation(null)}
                className="p-1 rounded-lg hover:bg-[var(--bg-hover)] text-[var(--text-muted)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="py-4 space-y-3">
              <div className="flex items-center justify-between bg-[var(--bg-inset)] p-3 rounded-xl border border-[var(--border)] text-xs">
                <div>
                  <span className="text-[var(--text-muted)] block text-[10px] uppercase font-semibold">Lesson</span>
                  <span className="font-bold text-[var(--text-primary)]">{previewCitation.lesson_title}</span>
                </div>
                <div className="text-right">
                  <span className="text-[var(--text-muted)] block text-[10px] uppercase font-semibold">Page Reference</span>
                  <span className="font-bold text-amber-600">
                    PDF Page {previewCitation.pdf_page} {previewCitation.book_page ? `(Book P. ${previewCitation.book_page})` : ""}
                  </span>
                </div>
              </div>
              <div>
                <span className="text-[11px] font-bold text-[var(--text-secondary)] uppercase tracking-wider block mb-1.5">
                  Verified Source Passage:
                </span>
                <div className="p-3.5 rounded-xl bg-[var(--bg-inset)] border border-[var(--border)] text-xs sm:text-sm text-[var(--text-primary)] leading-relaxed italic">
                  &ldquo;{previewCitation.snippet || "Verified textbook passage grounding this response."}&rdquo;
                </div>
              </div>
            </div>
            <div className="pt-3 border-t border-[var(--border)] flex justify-end">
              <button
                onClick={() => setPreviewCitation(null)}
                className="px-4 py-2 rounded-xl bg-amber-600 text-white text-xs font-semibold hover:bg-amber-700 transition-colors shadow-xs"
              >
                Close Preview
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── History Chat History Drawer ── */}
      {showHistoryDrawer && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex justify-end">
          <div className="bg-[var(--bg-card)] border-l border-[var(--border)] w-full max-w-sm h-full flex flex-col shadow-2xl animate-in slide-in-from-right duration-200">
            {/* Drawer Header */}
            <div className="p-4 border-b border-[var(--border)] flex items-center justify-between">
              <div className="flex items-center gap-2">
                <MessageSquare className="w-4 h-4 text-amber-600" />
                <h3 className="text-sm font-bold text-[var(--text-primary)]">History Chat History</h3>
              </div>
              <button
                onClick={() => setShowHistoryDrawer(false)}
                className="p-1 rounded-lg hover:bg-[var(--bg-hover)] text-[var(--text-muted)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Action: New History Chat */}
            <div className="p-3 border-b border-[var(--border)] space-y-2">
              <button
                onClick={handleStartNewHistoryChat}
                className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold shadow-xs transition-colors"
              >
                <Plus className="w-4 h-4" />
                <span>New History Inquiry</span>
              </button>

              <a
                href="/chat/subject/history?persona=jijamata"
                className="w-full flex items-center justify-center gap-1.5 py-1.5 px-3 rounded-xl border border-[var(--border)] bg-[var(--bg-secondary)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)] text-xs font-medium transition-colors"
              >
                <ExternalLink className="w-3.5 h-3.5 text-blue-500" />
                <span>Open General History Studio</span>
              </a>
            </div>

            {/* Saved Conversations List */}
            <div className="flex-1 overflow-y-auto p-3 space-y-2">
              <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)] px-1">
                Saved Conversations ({historyConversations.length})
              </div>

              {historyConversations.length === 0 ? (
                <div className="py-12 px-4 text-center text-[var(--text-muted)] text-xs">
                  <MessageSquare className="w-8 h-8 mx-auto mb-2 opacity-30 text-amber-600" />
                  <p className="font-semibold">No saved conversations yet.</p>
                  <p className="text-[11px] mt-1 text-[var(--text-secondary)]">Ask a question to start saving conversations!</p>
                </div>
              ) : (
                historyConversations.map((conv) => {
                  const isActive = conv.id === session?.session_id;
                  return (
                    <div
                      key={conv.id}
                      onClick={() => handleSelectSavedSession(conv)}
                      className={`group flex items-center justify-between gap-2.5 p-3 rounded-xl cursor-pointer text-xs transition-all border ${
                        isActive
                          ? "bg-amber-500/10 border-amber-500/40 text-[var(--text-primary)] font-semibold shadow-xs"
                          : "border-[var(--border)] bg-[var(--bg-secondary)] hover:bg-[var(--bg-hover)] text-[var(--text-primary)]"
                      }`}
                    >
                      <div className="flex items-center gap-2.5 min-w-0 flex-1">
                        <div className="w-7 h-7 rounded-full overflow-hidden border border-amber-500/30 shrink-0">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={conv.personaAvatar || "/avatars/history/jijamata.svg"}
                            alt={conv.personaName}
                            className="w-full h-full object-cover"
                          />
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-xs font-bold leading-tight">{conv.title}</p>
                          <div className="flex items-center gap-2 text-[10px] text-[var(--text-muted)] mt-0.5">
                            <span>{conv.personaName}</span>
                            <span>·</span>
                            <span>{conv.messages?.length || 0} msgs</span>
                          </div>
                        </div>
                      </div>

                      <button
                        onClick={(e) => handleDeleteSavedSession(conv.id, e)}
                        className="opacity-0 group-hover:opacity-100 p-1.5 rounded-lg hover:bg-red-500/10 text-[var(--text-muted)] hover:text-red-500 transition-all"
                        title="Delete conversation"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })
              )}
            </div>

            {/* Drawer Footer */}
            <div className="p-3 border-t border-[var(--border)] bg-[var(--bg-secondary)] text-[11px] text-[var(--text-muted)] flex items-center justify-between">
              <a href="/subjects/history" className="hover:text-amber-600 flex items-center gap-1 font-semibold">
                <ArrowLeft className="w-3 h-3" />
                <span>History Hub</span>
              </a>
              <span>4 Approved Personas</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

