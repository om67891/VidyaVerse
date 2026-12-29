"use client";
import { useEffect, useRef, useState } from "react";
import { Send, Plus, X, Sparkles, Square, Lock } from "lucide-react";
import { api } from "@/lib/api";
import RichMarkdown from "@/components/RichMarkdown";
import DiagramBlockRenderer from "@/components/VisualLearning/DiagramBlockRenderer";
import { SpeakTextButton } from "@/components/VoiceControls";
import type { LanguageCode, ResponseBlock } from "@/types/contracts";

type Guide = { persona_id: string; name: string; avatar_url: string; description?: string };
type Thread = { conversation_id: string; title: string; persona_id: string };
type Citation = {
  chapter_title: string;
  physical_page: number;
  printed_page?: string;
  snippet: string;
};
type Turn = {
  role: string;
  content: string;
  speaker_persona_id?: string | null;
  error?: boolean;
  blocks?: ResponseBlock[];
  citations?: Citation[];
  suggested_actions?: { label: string; params?: { prompt?: string } }[];
};
type VoiceProfileMap = Record<string, { voice: string; gender: string; speed: number; tone: string }>;
type ChatUiState = "idle" | "sending" | "receiving" | "completed" | "error" | "cancelled";

const HISTORY_GUIDES = ["shivaji_maharaj", "jijamata", "shahaji_raje", "tanaji_malusare"];

export default function Tutor({ subject, origin, close }: { subject: string; origin: string; close: () => void }) {
  const isGlobal = subject === "global";
  const isHistory = subject === "history";
  const [people, setPeople] = useState<Guide[]>([]);
  // Never silently preselect Jijamata on History — require explicit user choice!
  const [pid, setPid] = useState(isGlobal ? "global_guide" : "");
  const [threads, setThreads] = useState<Thread[]>([]);
  const [threadId, setThreadId] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [uiState, setUiState] = useState<ChatUiState>("idle");
  const [lang, setLang] = useState("en");
  const [voiceProfiles, setVoiceProfiles] = useState<VoiceProfileMap>({});

  const abortRef = useRef<AbortController | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const runIdRef = useRef(0);
  const tailRef = useRef<HTMLDivElement>(null);

  const busy = uiState === "sending" || uiState === "receiving";
  const guide = people.find((p) => p.persona_id === pid);
  const title = isGlobal ? "Global AI" : "Ask " + (subject === "evs1" ? "EVS" : subject.charAt(0).toUpperCase() + subject.slice(1));

  useEffect(() => {
    let active = true;
    if (!isGlobal) {
      api
        .request<Guide[]>("/api/personas?subject_id=" + subject)
        .then((all) => {
          if (!active) return;
          const options = isHistory
            ? HISTORY_GUIDES.flatMap((id) => all.filter((p) => p.persona_id === id))
            : all.slice(0, 1);
          setPeople(options);
          // For History require explicit choice; for single-tutor subjects pick that sole tutor.
          if (!isHistory) setPid(options[0]?.persona_id || "");
        })
        .catch((e) => {
          if (active) setErrorMsg(String(e));
        });
    }
    api
      .request<{ persona_profiles?: VoiceProfileMap }>("/api/tts/status")
      .then((s) => {
        if (active && s.persona_profiles) setVoiceProfiles(s.persona_profiles);
      })
      .catch(() => {});
    api
      .request<{ conversations: Thread[] }>("/api/v2/conversations?chat_scope=subject&subject_id=" + subject)
      .then((r) => {
        if (active) setThreads(r.conversations || []);
      })
      .catch((e) => {
        if (active) setErrorMsg(String(e));
      });
    return () => {
      active = false;
      runIdRef.current += 1;
      if (timerRef.current) clearTimeout(timerRef.current);
      abortRef.current?.abort();
    };
  }, [subject, isGlobal, isHistory]);

  useEffect(() => {
    tailRef.current?.scrollIntoView({ block: "nearest" });
  }, [turns, uiState]);

  function cancelInFlight(reason?: string) {
    runIdRef.current += 1;
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    abortRef.current?.abort();
    abortRef.current = null;
    if (reason) {
      setUiState("cancelled");
      setErrorMsg(reason);
    } else {
      setUiState("idle");
    }
  }

  async function loadThread(id: string) {
    cancelInFlight();
    setErrorMsg("");
    setInput("");
    setTurns([]);
    setThreadId(id);
    if (!id) {
      setPid(isGlobal ? "global_guide" : isHistory ? "" : people[0]?.persona_id || "");
      return;
    }
    const myRun = ++runIdRef.current;
    setUiState("receiving");
    try {
      const data = await api.request<Thread & { messages: Turn[] }>("/api/v2/conversations/" + id);
      if (runIdRef.current !== myRun) return;
      setPid(data.persona_id || (isGlobal ? "global_guide" : ""));
      setTurns(data.messages || []);
      setUiState("completed");
    } catch (e) {
      if (runIdRef.current !== myRun) return;
      setErrorMsg(String(e));
      setUiState("error");
    }
  }

  async function send(rawText: string) {
    const text = rawText.trim();
    if (!pid || busy || !text) return;

    const myRun = ++runIdRef.current;
    const controller = new AbortController();
    abortRef.current = controller;
    if (timerRef.current) clearTimeout(timerRef.current);
    // Bounded 45s client timeout prevents endless "Working on it…" spinner.
    timerRef.current = setTimeout(() => {
      if (runIdRef.current === myRun) {
        controller.abort("timeout");
      }
    }, 45_000);

    setUiState("sending");
    setErrorMsg("");
    setInput("");
    const userTurn: Turn = { role: "user", content: text };
    const baseTurns = [...turns];
    setTurns([...baseTurns, userTurn]);

    try {
      const r = await api.request<{
        conversation_id: string;
        speaker_persona_id?: string | null;
        status?: string;
        error_code?: string | null;
        error_message?: string | null;
        blocks: ResponseBlock[];
        actions?: Turn["suggested_actions"];
        citations?: Citation[];
      }>("/api/v2/chat", {
        method: "POST",
        signal: controller.signal,
        body: JSON.stringify({
          conversation_id: threadId || null,
          client_message_id: crypto.randomUUID(),
          text,
          language: lang,
          persona_id: pid,
          scope: {
            subject_id: subject,
            standard: 4,
            scope_type: "subject",
            launch_chapter_id: isGlobal ? null : origin || null,
          },
        }),
      });
      if (runIdRef.current !== myRun) return;

      const failed = r.status === "failed" || Boolean(r.error_code);
      if (r.conversation_id) {
        setThreadId(r.conversation_id);
        if (!threadId) {
          setThreads((old) => [{ conversation_id: r.conversation_id, title: text.slice(0, 48), persona_id: pid }, ...old]);
        }
      }
      const firstPayload = r.blocks?.[0]?.payload as Record<string, unknown> | undefined;
      const md = String(firstPayload?.markdown || firstPayload?.text || r.error_message || "");

      if (failed) {
        setTurns([
          ...baseTurns,
          userTurn,
          {
            role: "assistant",
            error: true,
            content:
              r.error_code === "QUOTA_EXHAUSTED"
                ? "The AI tutor quota limit is reached right now. Please retry shortly — your story and quizzes keep working locally."
                : md || "The tutor could not answer right now. Please retry.",
            citations: [],
            suggested_actions: [],
          },
        ]);
        setInput(text);
        setUiState("error");
      } else {
        setTurns([
          ...baseTurns,
          userTurn,
          {
            role: "assistant",
            content: md,
            speaker_persona_id: r.speaker_persona_id || pid,
            blocks: r.blocks || [],
            citations: r.citations || [],
            suggested_actions: r.actions || [],
          },
        ]);
        setUiState("completed");
      }
    } catch (e) {
      if (runIdRef.current !== myRun) return;
      setTurns(baseTurns);
      setInput(text);
      if (controller.signal.aborted) {
        const timedOut = controller.signal.reason === "timeout";
        setErrorMsg(timedOut ? "Request timed out. You can retry your question." : "Stopped. You can edit your question.");
        setUiState(timedOut ? "error" : "cancelled");
      } else {
        setErrorMsg(String(e));
        setUiState("error");
      }
    } finally {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      if (runIdRef.current === myRun) {
        abortRef.current = null;
      }
    }
  }

  return (
    <aside className="tutor" role="region" aria-label={title}>
      <div className="row">
        <Sparkles />
        <strong>{title}</strong>
        <button disabled={false} className="push goldline" onClick={() => loadThread("")}>
          <Plus size={14} /> New chat
        </button>
        <button
          onClick={() => {
            cancelInFlight();
            close();
          }}
          aria-label="Close chat"
        >
          <X />
        </button>
      </div>
      <small>{isGlobal ? "Neutral Standard IV guide · All subjects" : "Educational AI roleplay · Whole subject"}</small>
      <div className="row">
        <select disabled={busy} aria-label="Chat history" value={threadId} onChange={(e) => loadThread(e.target.value)}>
          <option value="">Chat history</option>
          {threads.map((t) => (
            <option key={t.conversation_id} value={t.conversation_id}>
              {t.title}
            </option>
          ))}
        </select>
        <select aria-label="Reply language" value={lang} onChange={(e) => setLang(e.target.value)}>
          <option value="en">English</option>
          <option value="mr">मराठी</option>
          <option value="hi">हिन्दी</option>
        </select>
      </div>

      {!isGlobal && isHistory && !threadId && (
        <>
          {!pid && <div className="persona-chooser-hint">Choose a guide below to begin your History conversation.</div>}
          <div className="guides" role="group" aria-label="Choose a History guide">
            {people.map((p) => (
              <button key={p.persona_id} disabled={busy} aria-pressed={pid === p.persona_id} onClick={() => setPid(p.persona_id)}>
                <span style={{ backgroundImage: "url(" + p.avatar_url + ")" }} />
                {p.name}
              </button>
            ))}
          </div>
        </>
      )}

      {!isGlobal && (threadId || (!isHistory && guide)) && guide && (
        <div className="persona-card-locked">
          <span className="avatar" style={{ backgroundImage: "url(" + guide.avatar_url + ")" }} />
          <div>
            <strong>{guide.name}</strong>
            <small>
              {threadId ? "Guide locked for this chat — click New chat to switch" : "Subject guide"}
              {voiceProfiles[guide.persona_id]
                ? ` · Voice: ${voiceProfiles[guide.persona_id].voice} (${voiceProfiles[guide.persona_id].tone})`
                : ""}
            </small>
          </div>
          {threadId && <Lock size={14} style={{ marginLeft: "auto", color: "#f4bc66" }} aria-label="Locked persona" />}
        </div>
      )}

      <section className="turns" aria-live="polite">
        {!turns.length && (
          <article>
            {isHistory && !pid
              ? "Select one of the four History guides above to start chatting."
              : `What would you like to explore${guide ? " with " + guide.name : ""}?`}
          </article>
        )}
        {turns.map((m, i) => (
          <article key={i} className={m.role === "user" ? "mine" : ""}>
            {m.role === "user" ? (
              m.content
            ) : (
              <>
                <RichMarkdown content={m.content} subjectId={subject} dark />
                {!m.error && m.content.trim() && (
                  <div className="mt-2">
                    <SpeakTextButton
                      text={m.content}
                      language={(lang === "hi" || lang === "mr" ? lang : "en") as LanguageCode}
                      personaId={m.speaker_persona_id || pid || null}
                      onError={(err) => setErrorMsg(err)}
                    />
                  </div>
                )}
              </>
            )}
            {!m.error &&
              m.blocks?.filter((b) => b.type !== "text").map((b) => <DiagramBlockRenderer block={b} key={b.block_id} />)}
            {!m.error &&
              m.citations?.map((c, n) => (
                <details key={n}>
                  <summary>
                    {c.chapter_title} · {c.printed_page ? `p. ${c.printed_page} (PDF ${c.physical_page})` : `PDF ${c.physical_page}`}
                  </summary>
                  {c.snippet}
                </details>
              ))}
            {!m.error &&
              i === turns.length - 1 &&
              m.suggested_actions?.slice(0, 3).map((a, n) => (
                <button key={n} className="goldline" disabled={busy} onClick={() => send(a.params?.prompt || a.label)}>
                  {a.label}
                </button>
              ))}
          </article>
        ))}
        {busy && <p className="tutor-status">{uiState === "sending" ? "Sending & loading textbook context…" : "Loading conversation…"}</p>}
        {errorMsg && (
          <p role="alert">
            {errorMsg}{" "}
            {input.trim() && pid && !busy && (
              <button className="goldline" onClick={() => send(input)}>
                Retry
              </button>
            )}
          </p>
        )}
        <div ref={tailRef} />
      </section>

      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault();
          void send(input);
        }}
      >
        <input
          aria-label="Ask your tutor"
          disabled={!pid || busy}
          placeholder={pid ? "Ask a question…" : "Choose a guide above first…"}
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        {busy ? (
          <button type="button" aria-label="Stop" onClick={() => cancelInFlight("Stopped. You can edit your question.")}>
            <Square />
          </button>
        ) : (
          <button className="primary" disabled={!input.trim() || !pid} aria-label="Send">
            <Send size={17} />
          </button>
        )}
      </form>
    </aside>
  );
}
