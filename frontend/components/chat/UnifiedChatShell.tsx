"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import Image from "next/image";
import { Send, BookOpen, AlertTriangle, Loader2, X, FileText, Globe, Paperclip, Image as ImageIcon, RotateCcw } from "lucide-react";
import Navbar from "@/components/Navbar";
import ChatSidebar, { type SidebarConversationItem } from "@/components/ChatSidebar";
import { SinglePersonaAvatar } from "@/components/Avatar";
import PersonaSelectionModal from "@/components/personas/PersonaSelectionModal";
import Revision from "@/components/Revision";
import RichMarkdown from "@/components/RichMarkdown";
import DiagramBlockRenderer from "@/components/VisualLearning/DiagramBlockRenderer";
import { VoiceInputButton, SpeakTextButton } from "@/components/VoiceControls";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";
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

  const { user, loading: authLoading } = useAuth();

  const [subject, setSubject] = useState<Subject | null>(null);
  const [chapter, setChapter] = useState<Chapter | null>(null);
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [activePersona, setActivePersona] = useState<Persona | null>(null);
  const [conversations, setConversations] = useState<SidebarConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<ChatTurnMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [personaModalOpen, setPersonaModalOpen] = useState(false);
  const [language, setLanguage] = useState<LanguageCode>("en");
  const [lengthPref, setLengthPref] = useState<LengthPreference>("standard");
  const [previewCitation, setPreviewCitation] = useState<Record<string, unknown> | null>(null);
  const [attachmentNote, setAttachmentNote] = useState<string | null>(null);
  const [attachmentIds, setAttachmentIds] = useState<string[]>([]);
  const [generatedMedia, setGeneratedMedia] = useState<{ job_id: string; caption?: string; asset_path?: string } | null>(null);
  const [hasLegacyThreads, setHasLegacyThreads] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);


  const practiceRef=useRef<HTMLDetailsElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const chatScope = chapterId ? "chapter" : "subject";

  const scrollToBottom = () => {
    setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
  };

  // Load Subject, optional Chapter, and Persona list + URL persona validation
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

        // Strict URL ?persona= validation (NEVER overridden by localStorage)
        const val = await fetch(
          `/api/personas/validate?subject_id=${encodeURIComponent(subjectId)}${
            chapterId ? `&chapter_id=${encodeURIComponent(chapterId)}` : ""
          }${urlPersonaParam ? `&persona_id=${encodeURIComponent(urlPersonaParam)}` : ""}`,
          { credentials: "include" }
        ).then((r) => r.json());

        if (!active) return;
        const resolvedId = val.resolved_persona_id;
        const matched = pList.find((p) => p.persona_id === resolvedId) || pList[0] || null;
        setActivePersona(matched);
        if (val.notice) {
          setNotice(val.notice);
        }
      } catch (e) {
        if (active) setErrorMsg(e instanceof Error ? e.message : "Failed to initialize subject.");
      }
    }
    initMeta();
    return () => {
      active = false;
    };
  }, [subjectId, chapterId, urlPersonaParam]);

  // Load scoped conversations when authenticated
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
      const scopedLegacy = chatStorage.getScopedConversations(
        chatScope,
        chapterId || subjectId
      );
      if (active) {
        setHasLegacyThreads(scopedLegacy.length > 0);
      }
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
          persona_id: c.personaId || activePersona?.persona_id || "vidya_general",
          title: c.title,
          messages: (c.messages || []).map((m) => ({
            role: m.role,
            content: m.content,
            timestamp: m.timestamp,
          })),
        }))
      );
      // Retain original browser history even when only some threads can be imported.
      setHasLegacyThreads(false);
      setNotice(`Imported ${res.imported_count} previous conversation(s) to your account.`);
      await refreshConversations();
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Failed to import local history.");
    }
  }, [chatScope, chapterId, subjectId, activePersona, refreshConversations]);

  // Restore specific conversation if ?conversationId= is set AND matches scope/persona
  useEffect(() => {
    if (!user || !urlConvParam || personas.length === 0) return;
    let active = true;
    async function restore() {
      const res = await fetch(`/api/v2/conversations/${encodeURIComponent(urlConvParam!)}`, {
        credentials: "include",
      });
      if (!active || !res.ok) return;
      const conv = await res.json();
      if (!active) return;
      if (conv.subject_id !== subjectId || (conv.chapter_id || null) !== chapterId || !personas.some(p => p.persona_id === conv.persona_id)) {
        setNotice("Opened a conversation matching a different subject; started a fresh thread here.");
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
  }, [user, urlConvParam, personas, subjectId, chapterId]);

  const handleSelectConversation = async (conv: SidebarConversationItem) => {
    setErrorMsg(null);
    setNotice(null);
    if (sending) return;
    setAttachmentIds([]);
    setAttachmentNote(null);
    router.push("?conversationId=" + encodeURIComponent(conv.conversation_id));
  };

  const handleNewChat = () => {
    if (sending) return;
    router.push("?persona=" + encodeURIComponent(activePersona?.persona_id || ""));
    setAttachmentIds([]);
    setAttachmentNote(null);
    setActiveConvId(undefined);
    setMessages([]);
    setErrorMsg(null);
  };

  const handleSend = async (overrideText?: string, overrideLength?: LengthPreference) => {
    const cleanText = (overrideText ?? inputText).trim();
    if (!cleanText || sending || !activePersona || !user) return;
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
          scope_type: chatScope,
        },
        persona_id: activePersona.persona_id,
        attachment_ids: outgoingAttachmentIds,
        language,
        length_preference: overrideLength || lengthPref,
      });

      setActiveConvId(resp.conversation_id);
      if (!activeConvId) router.replace("?conversationId=" + encodeURIComponent(resp.conversation_id));
      if (outgoingAttachmentIds.length > 0 && resp.status!=="failed") {
        setAttachmentIds([]);
        setAttachmentNote(null);
      }
      const textBlk = resp.blocks.find((b) => b.type === "text");
      const md = String(textBlk?.payload?.markdown || "");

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
      setErrorMsg(e instanceof Error ? e.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  };

  const openCitationPreview = async (chunkId?: string | null) => {
    if (!chunkId) return;
    try {
      const res = await fetch(`/api/citations/${encodeURIComponent(chunkId)}/preview`, { credentials: "include" });
      if (!res.ok) throw new Error("This source is no longer available.");
      setPreviewCitation(await res.json());
    } catch (e) {setErrorMsg(String(e))}
  };

  return (
    <div className="h-dvh flex flex-col overflow-hidden bg-slate-50">
      <Navbar />

      {!authLoading && !user ? (
        <main className="flex-1 flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-white border border-slate-200 rounded-2xl p-6 text-center space-y-4 shadow-sm">
            <h1 className="text-xl font-bold text-slate-900">Sign In to Continue Tutoring</h1>
            <p className="text-sm text-slate-600">
              Your conversations, progress, and textbook citations are privately tied to your student account.
            </p>
            <Link
              href="/login"
              className="inline-flex items-center justify-center px-5 py-2.5 rounded-xl bg-amber-600 text-white font-semibold text-sm hover:bg-amber-700"
            >
              Go to Student / Faculty Sign In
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
            onChangeGuide={() => !sending && setPersonaModalOpen(true)}
            onImportLegacy={handleImportLegacy}
            hasLegacyThreads={hasLegacyThreads}
            scopeTitle={subject?.name || subjectId.toUpperCase()}
            scopeSubtitle={chapter ? `Ch ${chapter.chapter_number}: ${chapter.title}` : "Subject-Wide Tutor"}
            currentPersonaName={activePersona?.name || "Loading..."}
            currentPersonaAvatar={activePersona?.avatar_url || undefined}
            subjectId={subjectId}
          />

          <main className="flex-1 flex flex-col min-w-0 min-h-0 overflow-hidden bg-white">
            {/* Sub-header with active guide, scope badge & language/length selectors */}
            <div className="border-b border-slate-200 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 bg-slate-50/80">
              <div className="flex items-center gap-3 min-w-0">
                <SinglePersonaAvatar
                  src={activePersona?.avatar_url || undefined}
                  name={activePersona?.name || "Guide"}
                  subjectId={subjectId}
                  size={36}
                />
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h1 className="text-sm font-bold text-slate-900 truncate">
                      {activePersona?.name || "Curriculum Guide"}
                    </h1>
                    <span className="px-2 py-0.5 text-[10px] font-bold uppercase rounded-full bg-amber-100 text-amber-900">
                      Educational Roleplay
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 truncate">
                    {subject?.standard ? `Std ${subject.standard} • ` : ""}
                    {chapter ? `Chapter ${chapter.chapter_number}: ${chapter.title}` : "Full Subject Scope"}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 text-xs">
                <Globe size={14} className="text-slate-500" />
                <select
                  aria-label="Tutor language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as LanguageCode)}
                  className="border border-slate-300 rounded-lg px-2 py-1 bg-white text-slate-700 font-medium"
                >
                  <option value="en">English</option>
                  <option value="hi">Hindi (हिंदी)</option>
                  <option value="mr">Marathi (मराठी)</option>
                </select>
                <select
                  aria-label="Response detail level"
                  value={lengthPref}
                  onChange={(e) => setLengthPref(e.target.value as LengthPreference)}
                  className="border border-slate-300 rounded-lg px-2 py-1 bg-white text-slate-700 font-medium"
                >
                  <option value="short">Short</option>
                  <option value="standard">Balanced</option>
                  <option value="detailed">Detailed</option>
                </select>
              </div>
            </div>

            {notice && (
              <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 text-xs text-amber-900 flex items-center justify-between">
                <span>{notice}</span>
                <button onClick={() => setNotice(null)} className="text-amber-700 hover:underline cursor-pointer">Dismiss</button>
              </div>
            )}

            {chapterId && <details ref={practiceRef} className="bg-indigo-50 px-4 py-2 text-sm max-h-[40dvh] overflow-y-auto">
              <summary className="cursor-pointer font-semibold text-indigo-900">Chapter revision & practice</summary>
              <Revision key={chapterId} chapterId={chapterId} subjectId={subjectId}/>
            </details>}
            <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
              {messages.length === 0 ? (
                <div className="max-w-xl mx-auto mt-10 text-center space-y-4">
                  <div className="inline-flex p-3 rounded-2xl bg-amber-50 border border-amber-200">
                    <BookOpen className="w-7 h-7 text-amber-700" />
                  </div>
                  <h2 className="text-lg font-bold text-slate-900">
                    Learn with {activePersona?.name || "your Tutor"}
                  </h2>
                  <p className="text-sm text-slate-600">{activePersona?.card_summary}</p>
                  <div className="flex flex-wrap justify-center gap-2 pt-2">
                    {[
                      "What are the main topics here?",
                      "Give me a quick hint or practice question",
                      subjectId === "mathematics" ? "Draw a 45-degree and 90-degree angle" : "Who are the key figures in this chapter?",
                    ].map((starter) => (
                      <button
                        key={starter}
                        onClick={() => handleSend(starter)}
                        className="px-3 py-1.5 rounded-full text-xs font-medium bg-slate-100 hover:bg-amber-100 text-slate-800 border border-slate-200 transition-colors cursor-pointer"
                      >
                        {starter}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((m, idx) => (
                  <div
                    key={m.message_id}
                    className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start max-w-3xl"}`}
                  >
                    {m.role === "assistant" && (
                      <SinglePersonaAvatar
                        src={activePersona?.avatar_url || undefined}
                        name={activePersona?.name || "Tutor"}
                        subjectId={subjectId}
                        size={32}
                      />
                    )}
                    <div
                      className={`rounded-2xl px-4 py-3 text-sm ${
                        m.role === "user"
                          ? "bg-slate-900 text-white max-w-xl"
                          : "bg-slate-50 border border-slate-200 text-slate-800 min-w-0 flex-1"
                      }`}
                    >
                      {m.role === "user" ? (
                        <p className="whitespace-pre-wrap">{m.content}</p>
                      ) : (
                        <div className="space-y-3">
                          <RichMarkdown content={m.content} />
                          <div className="flex flex-wrap items-center gap-2 pt-1">
                            <SpeakTextButton text={m.content} language={language} />
                            {m.mode==="general_knowledge" && m.content.length>90 && m.model_provider==="groq" && <small>General explanation</small>}
                            {m.mode==="insufficient_evidence" && <small>Limited textbook evidence</small>}
                            {m.content.length>160 && m.mode!=="error" && <details className="w-full text-sm">
                              <summary className="cursor-pointer font-semibold text-indigo-800">Study slides · video unavailable</summary>
                              {m.content.split(/\n+|(?<=[.!?।])\s+/).filter(Boolean).map((line,i)=>
                                <div key={i} className="border-l-2 border-indigo-300 p-2 my-2"><RichMarkdown content={line}/><SpeakTextButton language={language} text={line}/></div>)}
                            </details>}
                          </div>
                          {(m.blocks || []).map((b) => b.type === "quiz" && chapterId ?
                            <Revision key={b.block_id} chapterId={chapterId} subjectId={subjectId}/> : (
                            <DiagramBlockRenderer key={b.block_id} block={b} />
                          ))}
                          {m.citations && m.citations.length > 0 && (
                            <div className="pt-2 border-t border-slate-200/80 flex flex-wrap gap-1.5">
                              {m.citations.map((cit) => (
                                <button
                                  key={cit.evidence_id}
                                  onClick={() => openCitationPreview(cit.chunk_id)}
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white border border-slate-300 text-[11px] font-medium text-slate-700 hover:bg-blue-50 hover:border-blue-300 cursor-pointer"
                                >
                                  <FileText size={11} className="text-blue-600" />
                                  {cit.chapter_title} {cit.physical_page ? `p.${cit.physical_page}` : ""}
                                </button>
                              ))}
                            </div>
                          )}
                          {m.actions && m.actions.length > 0 && (
                            <div className="flex flex-wrap gap-2 pt-1">
                              {m.actions.map((act) => {
                                if ((act.kind==="quiz_start"||act.kind==="story_resume") && chapterId) {
                                  return <button key={act.action_id} className="rounded-full px-3 py-2 text-xs font-semibold bg-indigo-700 text-white hover:bg-indigo-800"
                                    onClick={()=>{const panel=practiceRef.current;if(panel){panel.open=true;panel.querySelector("summary")?.focus()}}}>{act.label}</button>
                                }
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
                                      className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 transition-colors cursor-pointer disabled:opacity-50"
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
                                    disabled={sending}
                                    className="px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 hover:bg-amber-100 text-amber-900 border border-amber-200 transition-colors cursor-pointer disabled:opacity-50"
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
                  </div>
                ))
              )}

              {sending && (
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <Loader2 className="w-4 h-4 animate-spin text-amber-600" />
                  <span>{activePersona?.name || "Tutor"} is preparing an answer...</span>
                </div>
              )}

              {errorMsg && (
                <div role="alert" className="flex items-center gap-2 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2">
                  <AlertTriangle size={15} />
                  <span>{errorMsg}</span>
                </div>
              )}

              <div ref={bottomRef} />
            </div>

            {/* Composer with Voice STT, Worksheet Upload, and Illustrated Job */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend();
              }}
              className="border-t border-slate-200 p-3 sm:p-4 bg-white space-y-2"
            >
              {attachmentNote && (
                <div className="max-w-4xl mx-auto text-xs bg-indigo-50 border border-indigo-200 text-indigo-900 rounded-lg px-3 py-1.5 flex items-center justify-between">
                  <span>{attachmentNote}</span>
                  <button
                    type="button"
                    onClick={() => {
                      setAttachmentNote(null);
                      setAttachmentIds([]);
                      setGeneratedMedia(null);
                    }}
                    className="text-indigo-700 hover:underline cursor-pointer"
                  >
                    Clear
                  </button>
                </div>
              )}
              {generatedMedia?.asset_path && (
                <div className="max-w-4xl mx-auto rounded-xl border border-slate-200 bg-slate-50 p-3 flex items-center gap-3">
                  <Image
                    src={generatedMedia.asset_path}
                    alt={generatedMedia.caption || "Educational illustration"}
                    width={120}
                    height={90}
                    unoptimized
                    className="rounded-lg object-cover border border-slate-200"
                  />
                  <div className="text-xs text-slate-700">
                    <p className="font-semibold">{generatedMedia.caption || "Generated Educational Illustration"}</p>
                    <p className="text-slate-500">Job: {generatedMedia.job_id}</p>
                  </div>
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
                        setAttachmentNote(`Attached ${f.name} (${res.attachment_id})`);
                      } else {
                        setAttachmentNote(res.uncertainty_note || `Attached ${f.name}`);
                      }
                    } catch (err) {
                      setErrorMsg(err instanceof Error ? err.message : "Worksheet upload failed.");
                    } finally {
                      e.target.value = "";
                    }
                  }}
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  aria-label="Upload worksheet or image"
                  title="Attach worksheet image or PDF"
                  className="p-2.5 rounded-xl border border-slate-300 bg-slate-100 hover:bg-slate-200 text-slate-700 cursor-pointer"
                >
                  <Paperclip size={16} />
                </button>
                <VoiceInputButton
                  language={language}
                  onTranscript={(txt) => setInputText((prev) => (prev ? `${prev} ${txt}` : txt))}
                  onError={(m) => setErrorMsg(m)}
                />
                <button
                  type="button"
                  title="Generate educational illustration job"
                  aria-label="Generate educational illustration"
                  onClick={async () => {
                    const topic = inputText.trim() || chapter?.title || subject?.name || "Science concept";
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
                        setAttachmentNote(`Illustration ready: ${job.caption || job.job_id}`);
                      } else {
                        setGeneratedMedia(null);
                        setAttachmentNote(`Illustration job (${job.status}): ${job.error_message || "Unavailable"}`);
                      }
                    } catch (err) {
                      setErrorMsg(err instanceof Error ? err.message : "Media job failed.");
                    }
                  }}
                  className="p-2.5 rounded-xl border border-slate-300 bg-slate-100 hover:bg-slate-200 text-slate-700 cursor-pointer"
                >
                  <ImageIcon size={16} />
                </button>
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder={`Ask ${activePersona?.name || "your tutor"} anything about ${chapter ? chapter.title : subject?.name || subjectId}...`}
                  disabled={!activePersona} aria-label="Ask your tutor" className="min-w-0 flex-1 border border-slate-300 rounded-xl px-4 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-amber-500/40 focus:border-amber-500"
                />
                <button
                  aria-label="Send" type="submit"
                  disabled={sending || !activePersona || !inputText.trim()}
                  className="px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold flex items-center gap-1.5 disabled:opacity-50 cursor-pointer"
                >
                  <Send size={15} />
                  <span className="hidden sm:inline">Send</span>
                </button>
              </div>
            </form>
          </main>
        </div>
      )}

      {/* Switch Guide Modal (switching persona creates a NEW conversation, preserving old one) */}
      <PersonaSelectionModal
        isOpen={personaModalOpen}
        onClose={() => setPersonaModalOpen(false)}
        subjectId={subjectId}
        subjectName={subject?.name || subjectId}
        chapterId={chapterId || undefined}
        chapterTitle={chapter?.title}
        onSelectPersona={(pid) => {
          setPersonaModalOpen(false);
          setAttachmentIds([]);
          setAttachmentNote(null);
          const base = chapterId ? `/chat/${chapterId}` : `/chat/subject/${subjectId}`;
          router.push(`${base}?persona=${encodeURIComponent(pid)}`);
          // Explicitly reset conversation so new persona opens a clean conversation without mutating old one
          setActiveConvId(undefined);
          setMessages([]);
          const chosen = personas.find((p) => p.persona_id === pid);
          if (chosen) setActivePersona(chosen);
        }}
      />

      {/* Citation Snippet Preview Modal */}
      {previewCitation && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-5 shadow-xl space-y-3 border border-slate-200">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                {String(previewCitation.chapter_title || "Textbook Reference")}
              </h3>
              <button type="button" aria-label="Close citation preview" onClick={() => setPreviewCitation(null)} className="text-slate-500 hover:text-slate-900 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <div className="text-xs text-slate-500">
              Std {String(previewCitation.standard || "")} • Physical Page {String(previewCitation.physical_page || "?")}
              {previewCitation.printed_page ? ` • Printed Page ${String(previewCitation.printed_page)}` : ""}
            </div>
            <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs text-slate-800 whitespace-pre-wrap max-h-64 overflow-y-auto">
              {String(previewCitation.snippet || "")}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
