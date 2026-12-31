"use client";
import { useState, useContext, useRef, useEffect, useCallback } from "react";
import { Play, Pause, RotateCcw, ChevronLeft, ChevronRight, Maximize, ClosedCaption, MessagesSquare, Check, Trophy, Volume2, Loader2 } from "lucide-react";
import Image from "next/image";
import { api } from "@/lib/api";
import { fetchVakyamAudio } from "@/lib/vakyamTts";
import { ChatContext, useFetch, nameOf } from "./Learning";
import ChapterQuizRunner from "./ChapterQuizRunner";
import StoryQuiz from "./StoryQuiz";
import SubjectVisuals from "./SubjectVisuals";
import { useAuth } from "@/components/auth/AuthContext";
import { STORY_QUIZZES } from "@/data/marathiChapter01Quiz";
import type { Std4QuizAttempt } from "@/types/contracts";
import { notifyQuizLockChanged } from "@/components/QuizLockBanner";

const SUBJECT_DEFAULT_VOICE_PERSONA: Record<string, string> = {
  history: "jijamata",
  marathi: "marathi_tutor",
  mathematics: "maths_guide",
  english: "english_tutor",
  evs1: "evs1_guide",
};

const HISTORY_VOICE_OPTIONS: Array<{ id: string; label: string }> = [
  { id: "jijamata", label: "Jijamata (Vidya)" },
  { id: "shivaji_maharaj", label: "Shivaji Maharaj (Vikram)" },
  { id: "shahaji_raje", label: "Shahaji Raje (Mohan)" },
  { id: "tanaji_malusare", label: "Tanaji Malusare (Yash)" },
  { id: "baji_prabhu_deshpande", label: "Baji Prabhu (Anand)" },
];

const PERSONA_VOICE_LABELS: Record<string, string> = {
  jijamata: "Vidya",
  shivaji_maharaj: "Vikram",
  shahaji_raje: "Mohan",
  tanaji_malusare: "Yash",
  baji_prabhu_deshpande: "Anand",
  marathi_tutor: "Kiran",
  maths_guide: "Amit",
  english_tutor: "Archana",
  evs1_guide: "Kavya",
  global_guide: "Vikram",
};

type Progress = { visited: string[]; done: string[]; last: string; unlocked: boolean; reviewed: boolean };
type Cue = { beat_id: string; start_ms: number; end_ms: number };
type Timing = { duration_ms: number; cues: Cue[]; ends: number[]; voice?: string; language?: string; timing_source?: string };
type AudioHi = { status: string; language: string; url: string | null };
type Scene = {
  id: string;
  title: string;
  text: string;
  narration_hi?: string | null;
  alt_text?: string | null;
  image: string | null;
  image_kind?: "new_native" | "legacy_draft" | "interactive_visual" | "pending";
  thumb: string | null;
  visual_type?: string | null;
  visual_data?: Record<string, unknown> | null;
  audio: string | null;
  timing_en?: Timing | null;
  audio_hi?: AudioHi | null;
  ends: number[];
  captions: string[];
};
type Lesson = {
  id: string;
  subject_id?: string;
  version: string;
  pages: string;
  objective: string;
  review_status?: string;
  quiz_count?: number;
  progress: Progress;
  video: null | { id: string; title: string; channel: string };
  scenes: Scene[];
  checks: { id: string; question: string; after_scene: number; options: { id: string; text: string }[] }[];
};

type PlayState = "loading" | "ready" | "autoplay_blocked" | "playing" | "paused" | "advancing" | "story_finished" | "media_error";

function fmtTime(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

export default function Reader({ cid, subject = "history" }: { cid: string; subject?: string }) {
  const { data, error } = useFetch<Lesson>("/api/reader/lesson/" + cid);
  return data ? (
    <Player key={cid + ":" + data.version} book={data} defaultSubject={subject} />
  ) : error ? (
    <p role="alert">
      {error} <button onClick={() => location.reload()}>Retry</button>
    </p>
  ) : (
    <p>Opening lesson…</p>
  );
}

function Player({ book, defaultSubject = "history" }: { book: Lesson; defaultSubject?: string }) {
  const { user } = useAuth();
  const storyQuiz = STORY_QUIZZES[book.id] || null;
  const bookSubject = book.subject_id || defaultSubject || "history";
  const subjectLabel = nameOf(bookSubject);
  const url = "/api/reader/lesson/" + book.id;
  const { subject, open } = useContext(ChatContext);
  const [state, setState] = useState<Progress>(book.progress);
  const [i, setIndex] = useState(() => Math.max(0, book.scenes.findIndex((s) => s.id === book.progress.last)));
  const [pstate, setPstate] = useState<PlayState>("ready");
  // Auto-advance defaults ON per Part 2 movie contract.
  const [auto, setAuto] = useState(true);
  const [cc, setCc] = useState(true);
  const [speed, setSpeed] = useState(1);
  const [audioLang, setAudioLang] = useState<"en" | "hi">("en");
  const [curSec, setCurSec] = useState(0);
  const [durSec, setDurSec] = useState(0);
  const [beatIdx, setBeatIdx] = useState(-1);
  const [note, setNote] = useState("");
  const [showResumeBanner, setShowResumeBanner] = useState(false);
  const [showCheck, setShowCheck] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [videoOpen, setVideoOpen] = useState(false);
  const [attempt, setAttempt] = useState<Std4QuizAttempt | null>(null);
  const [quizLoading, setQuizLoading] = useState(false);
  const [brokenImg, setBrokenImg] = useState<Record<string, boolean>>({});
  const [brokenAudio, setBrokenAudio] = useState<Record<string, boolean>>({});
  const [voicePersonaId, setVoicePersonaId] = useState<string>(
    SUBJECT_DEFAULT_VOICE_PERSONA[bookSubject] || "global_guide"
  );
  const [vakyamUrls, setVakyamUrls] = useState<Record<string, string>>({});
  const [vakyamLoading, setVakyamLoading] = useState(false);
  const [storyQuizOpen, setStoryQuizOpen] = useState(false);
  const [storyQuizMuted, setStoryQuizMuted] = useState(false);

  const audioRef = useRef<HTMLAudioElement>(null);
  const vakyamAbortRef = useRef<AbortController | null>(null);
  const vakyamUrlsRef = useRef<Map<string, string>>(new Map());
  const pendingVakyamAutoPlayRef = useRef(false);
  const panelRef = useRef<HTMLDivElement>(null);
  const stripRef = useRef<HTMLDivElement>(null);
  const saveQueueRef = useRef(Promise.resolve());
  // Authoritative generation token prevents stale ended/canplay races or double-advance.
  const genRef = useRef(0);
  const pendingPlayRef = useRef(false);
  const lastCueRef = useRef(-1);

  const scene = book.scenes[i];
  const question = book.checks.find((q) => q.after_scene === i + 1);
  const isLast = i === book.scenes.length - 1;
  const isMarathiBook = bookSubject === "marathi";
  const effectiveLang: "en" | "hi" | "mr" =
    isMarathiBook && audioLang === "en" ? "mr" : audioLang;
  const vakyamKey = `${scene.id}:${effectiveLang}:${voicePersonaId}`;
  const vakyamAudioUrl = vakyamUrls[vakyamKey] || null;
  const hasEnAudio = Boolean(scene.audio) && !brokenAudio[scene.id];
  const hasHiAudio = Boolean(scene.audio_hi?.url || scene.narration_hi);
  // Prefer generated Vakyam AI narration (per-persona tone); fall back to static WAV if any exists and user hasn't requested Vakyam.
  const effectiveAudioUrl =
    vakyamAudioUrl || (audioLang === "hi" && scene.audio_hi?.url ? scene.audio_hi.url : !isMarathiBook && hasEnAudio ? scene.audio : null);
  const playing = pstate === "playing";
  const voiceLabel = PERSONA_VOICE_LABELS[voicePersonaId] || "Vikram";

  useEffect(() => {
    const cache = vakyamUrlsRef.current;
    return () => {
      vakyamAbortRef.current?.abort();
      cache.forEach((u) => URL.revokeObjectURL(u));
      cache.clear();
    };
  }, []);
  const allDone = state.done.length >= book.scenes.length;
  const unfinishedIndices = book.scenes
    .map((s, idx) => (state.done.includes(s.id) ? -1 : idx))
    .filter((idx) => idx >= 0);

  const saveProgress = useCallback(
    (s: Scene, done = false) => {
      const body = JSON.stringify({ scene: s.id, version: book.version, event: crypto.randomUUID(), done });
      saveQueueRef.current = saveQueueRef.current.then(async () => {
        try {
          const next = await api.request<Progress>(url + "/progress", { method: "POST", body });
          setState(next);
          setNote("");
        } catch {
          setNote("Could not save progress. Mark understood again to retry.");
        }
      });
    },
    [book.version, url]
  );

  const pauseAudio = useCallback((showResume = false) => {
    genRef.current += 1;
    pendingPlayRef.current = false;
    if (vakyamAbortRef.current) {
      vakyamAbortRef.current.abort();
      vakyamAbortRef.current = null;
      setVakyamLoading(false);
    }
    const el = audioRef.current;
    if (el && !el.paused) el.pause();
    setPstate((prev) => (prev === "playing" || prev === "advancing" ? "paused" : prev));
    if (showResume) setShowResumeBanner(true);
  }, []);

  const goTo = useCallback(
    (n: number, resumeAuto = false) => {
      if (n < 0 || n >= book.scenes.length) return;
      genRef.current += 1;
      if (vakyamAbortRef.current) {
        vakyamAbortRef.current.abort();
        vakyamAbortRef.current = null;
        setVakyamLoading(false);
      }
      audioRef.current?.pause();
      setVideoOpen(false);
      setShowCheck(false);
      setFeedback("");
      setShowResumeBanner(false);
      setCurSec(0);
      lastCueRef.current = -1;
      setBeatIdx(-1);
      if (i === n) {
        if (audioRef.current) audioRef.current.currentTime = 0;
        if (resumeAuto && effectiveAudioUrl) {
          const tok = ++genRef.current;
          audioRef.current
            ?.play()
            .then(() => {
              if (genRef.current === tok) setPstate("playing");
            })
            .catch(() => {
              if (genRef.current === tok) setPstate("autoplay_blocked");
            });
        } else {
          setPstate("ready");
        }
        return;
      }
      pendingPlayRef.current = resumeAuto;
      setPstate(resumeAuto ? "advancing" : "ready");
      setIndex(n);
    },
    [book.scenes.length, effectiveAudioUrl, i]
  );

  // Sync active beat cue directly from HTMLMediaElement currentTime (retains previous cue across tiny 320ms gaps).
  const syncCueFromMs = useCallback(
    (ms: number) => {
      const cues = scene.timing_en?.cues;
      if (cues && cues.length > 0) {
        const hit = cues.findIndex((c) => ms >= c.start_ms && ms <= c.end_ms);
        if (hit >= 0) {
          lastCueRef.current = hit;
          setBeatIdx(hit);
        } else if (ms < cues[0].start_ms) {
          lastCueRef.current = 0;
          setBeatIdx(0);
        } else if (ms > cues[cues.length - 1].end_ms) {
          lastCueRef.current = cues.length - 1;
          setBeatIdx(cues.length - 1);
        } else if (lastCueRef.current >= 0) {
          setBeatIdx(lastCueRef.current);
        }
        return;
      }
      const ends = scene.ends || [];
      const fallback = ends.findIndex((t) => t > ms);
      setBeatIdx(fallback >= 0 ? fallback : Math.max(0, scene.captions.length - 1));
    },
    [scene.captions.length, scene.ends, scene.timing_en]
  );

  // Genuine end-of-audio completion (never fired by scrubbing or skipping).
  const handleEnded = useCallback(
    (tok: number) => {
      if (genRef.current !== tok) return;
      saveProgress(scene, true);
      if (isLast) {
        setPstate("story_finished");
        setBeatIdx(-1);
        if (storyQuiz && auto) {
          setStoryQuizOpen(true);
        }
        return;
      }
      if (auto && (hasEnAudio || Boolean(vakyamAudioUrl))) {
        goTo(i + 1, true);
      } else {
        setPstate("ready");
      }
    },
    [auto, goTo, hasEnAudio, i, isLast, saveProgress, scene, storyQuiz, vakyamAudioUrl]
  );

  // Scene change effect: record visited, apply playbackRate + pitch preservation, honor pending auto-advance.
  useEffect(() => {
    const el = audioRef.current;
    saveProgress(scene);
    const sEl = stripRef.current;
    const activeBtn = sEl?.querySelector('[aria-current="step"]') as HTMLElement | null;
    if (sEl && activeBtn) {
      // Scroll thumbnail strip horizontally only so the page title never hides under the fixed header.
      sEl.scrollLeft = Math.max(0, activeBtn.offsetLeft - sEl.clientWidth / 2 + activeBtn.clientWidth / 2);
    }
    if (el) {
      el.playbackRate = speed;
      if ("preservesPitch" in el) (el as HTMLAudioElement & { preservesPitch: boolean }).preservesPitch = true;
      if (pendingPlayRef.current) {
        pendingPlayRef.current = false;
        const tok = ++genRef.current;
        el.play()
          .then(() => {
            if (genRef.current === tok) setPstate("playing");
          })
          .catch(() => {
            if (genRef.current === tok) {
              setPstate("autoplay_blocked");
              setNote("Press Play to continue narration.");
            }
          });
      }
    }
    return () => {
      genRef.current += 1;
      el?.pause();
    };
    // Scene ID alone drives scene transitions; speed changes must never restart the scene.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scene.id]);

  // Pause narration whenever Ask History / Global AI opens; require explicit Resume on close.
  useEffect(() => {
    if (!subject) return;
    genRef.current += 1;
    pendingPlayRef.current = false;
    const el = audioRef.current;
    const wasPlaying = el ? !el.paused : false;
    if (el && !el.paused) el.pause();
    queueMicrotask(() => {
      setPstate((prev) => (prev === "playing" || prev === "advancing" ? "paused" : prev));
      if (wasPlaying) setShowResumeBanner(true);
      setVideoOpen(false);
    });
  }, [subject]);

  // Pause narration when tab is hidden.
  useEffect(() => {
    const onVis = () => {
      if (document.hidden) pauseAudio(false);
    };
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, [pauseAudio]);

  // Keyboard shortcuts (never intercept typing inside form controls).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName || "";
      if (["INPUT", "TEXTAREA", "SELECT", "BUTTON", "A"].includes(tag) || attempt) return;
      if (e.code === "Space" && effectiveAudioUrl) {
        e.preventDefault();
        const el = audioRef.current;
        if (!el) return;
        if (!el.paused) pauseAudio(false);
        else {
          const tok = ++genRef.current;
          el.play()
            .then(() => {
              if (genRef.current === tok) {
                setShowResumeBanner(false);
                setPstate("playing");
              }
            })
            .catch(() => setPstate("autoplay_blocked"));
        }
      } else if (e.key === "ArrowRight" && !isLast) goTo(i + 1, false);
      else if (e.key === "ArrowLeft" && i > 0) goTo(i - 1, false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [attempt, effectiveAudioUrl, goTo, i, isLast, pauseAudio]);

  async function startQuiz() {
    pauseAudio(false);
    setVideoOpen(false);
    setQuizLoading(true);
    try {
      await saveQueueRef.current;
      const result = await api.startChapterQuiz(book.id, bookSubject);
      setAttempt(result.attempt);
      notifyQuizLockChanged(result.quiz_lock);
    } catch (err) {
      setNote(String(err));
    } finally {
      setQuizLoading(false);
    }
  }

  useEffect(() => {
    if (typeof window !== "undefined" && window.location.search.includes("quiz=active")) {
      queueMicrotask(() => void startQuiz());
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const generateAndPlayVakyam = useCallback(async () => {
    if (vakyamAbortRef.current) {
      vakyamAbortRef.current.abort();
      vakyamAbortRef.current = null;
    }
    const existing = vakyamUrlsRef.current.get(vakyamKey);
    if (existing) {
      setVakyamUrls((prev) => (prev[vakyamKey] ? prev : { ...prev, [vakyamKey]: existing }));
      const el = audioRef.current;
      if (el) {
        const tok = ++genRef.current;
        el.playbackRate = speed;
        el.play()
          .then(() => {
            if (genRef.current === tok) {
              setShowResumeBanner(false);
              setPstate("playing");
            }
          })
          .catch(() => {
            if (genRef.current === tok) setPstate("autoplay_blocked");
          });
      }
      return;
    }

    const spokenParts = [
      scene.title.replace(/\s+/g, " "),
      audioLang === "hi" && scene.narration_hi ? scene.narration_hi : scene.text,
    ];
    if (isMarathiBook && question?.question) {
      spokenParts.push(`प्रश्न: ${question.question}`);
    } else if (book.id === "english_chapter_01" && question?.question) {
      spokenParts.push(`Question: ${question.question}`);
    }
    const spokenText = spokenParts.filter(Boolean).join(". ");

    const ac = new AbortController();
    vakyamAbortRef.current = ac;
    setVakyamLoading(true);
    setNote(`Generating explanation with Vakyam AI (${voiceLabel})…`);
    try {
      const playback = await fetchVakyamAudio({
        text: spokenText,
        personaId: voicePersonaId,
        language: effectiveLang,
        signal: ac.signal,
      });
      if (ac.signal.aborted) {
        playback.dispose();
        return;
      }
      playback.audio.pause();
      playback.audio.src = "";
      vakyamUrlsRef.current.set(vakyamKey, playback.objectUrl);
      pendingVakyamAutoPlayRef.current = true;
      setVakyamUrls((prev) => ({ ...prev, [vakyamKey]: playback.objectUrl }));
      setNote("");
    } catch (err) {
      if (ac.signal.aborted) return;
      setNote(err instanceof Error ? err.message : "Could not generate Vakyam AI narration.");
      setPstate("media_error");
    } finally {
      if (vakyamAbortRef.current === ac) vakyamAbortRef.current = null;
      setVakyamLoading(false);
    }
  }, [audioLang, effectiveLang, isMarathiBook, question, scene.narration_hi, scene.text, scene.title, speed, vakyamKey, voiceLabel, voicePersonaId]);

  useEffect(() => {
    if (!vakyamAudioUrl || !pendingVakyamAutoPlayRef.current) return;
    pendingVakyamAutoPlayRef.current = false;
    const el = audioRef.current;
    if (!el) return;
    const tok = ++genRef.current;
    el.playbackRate = speed;
    if ("preservesPitch" in el) (el as HTMLAudioElement & { preservesPitch: boolean }).preservesPitch = true;
    el.play()
      .then(() => {
        if (genRef.current === tok) {
          setShowResumeBanner(false);
          setPstate("playing");
        }
      })
      .catch(() => {
        if (genRef.current === tok) setPstate("autoplay_blocked");
      });
  }, [vakyamAudioUrl, speed]);

  useEffect(() => {
    if (!storyQuiz || !isLast) return;
    [storyQuiz.assets.storybook, storyQuiz.assets.valley, storyQuiz.assets.celebration].forEach((src) => {
      const img = new window.Image();
      img.src = src;
    });
  }, [isLast, storyQuiz]);

  const openStoryQuiz = useCallback(() => {
    pauseAudio(false);
    setVideoOpen(false);
    setShowCheck(false);
    saveProgress(scene, true);
    setStoryQuizOpen(true);
  }, [pauseAudio, saveProgress, scene]);

  if (storyQuiz && storyQuizOpen) {
    return (
      <section className="reading">
        <div ref={panelRef} className="player" style={{ padding: 0 }}>
          <StoryQuiz
            definition={storyQuiz}
            learnerKey={user?.user_id || "guest"}
            initialMuted={storyQuizMuted}
            onMutedChange={setStoryQuizMuted}
            panelRef={panelRef}
            onBackToLesson={() => {
              genRef.current += 1;
              setStoryQuizOpen(false);
            }}
            onReplayPoem={() => {
              genRef.current += 1;
              setStoryQuizOpen(false);
              goTo(0, false);
            }}
          />
        </div>
      </section>
    );
  }

  if (attempt) {
    return (
      <div className="legacy">
        <ChapterQuizRunner
          key={attempt.attempt_id}
          attempt={attempt}
          onJumpToSlide={(n) => {
            setAttempt(null);
            goTo(n - 1);
          }}
          onBackToSlides={() => setAttempt(null)}
          onRetake={startQuiz}
          onCompleted={() => {
            notifyQuizLockChanged({ locked: false });
            setNote("Test submitted. Your score is saved.");
          }}
        />
      </div>
    );
  }

  const isMarathi = bookSubject === "marathi";
  const isFormattedEnglish =
    book.id === "english_chapter_01" ||
    book.id === "evs1_chapter_01" ||
    book.id === "mathematics_chapter_01";
  const hasFormattedSlides = isMarathi || isFormattedEnglish;
  const marathiDigit = (n: number) => String(n).replace(/\d/g, (d) => "०१२३४५६७८९"[Number(d)]);
  const slideLabel = isMarathi ? `स्लाइड ${marathiDigit(i + 1)}` : isFormattedEnglish ? `Slide ${i + 1}` : `Scene ${i + 1}`;
  const displayDurSec = durSec > 0 ? durSec : scene.timing_en?.duration_ms ? scene.timing_en.duration_ms / 1000 : 0;
  const nextScene = book.scenes[i + 1];
  const hasVisual = Boolean(scene.visual_type && scene.visual_data);
  const imgUrl = !hasVisual && scene.image && !brokenImg[scene.id] ? scene.image : null;
  const isLegacyArt = Boolean(imgUrl) && scene.image_kind === "legacy_draft";
  const activeCaption = beatIdx >= 0 && scene.captions[beatIdx] ? scene.captions[beatIdx] : scene.captions[0] || scene.text;
  const activeToken = genRef.current;

  function togglePlay() {
    setVideoOpen(false);
    const el = audioRef.current;
    if (el && effectiveAudioUrl) {
      if (!el.paused) {
        pauseAudio(false);
        return;
      }
      const tok = ++genRef.current;
      el.playbackRate = speed;
      el.play()
        .then(() => {
          if (genRef.current === tok) {
            setShowResumeBanner(false);
            setPstate("playing");
          }
        })
        .catch(() => {
          if (genRef.current === tok) {
            setPstate("autoplay_blocked");
            setNote("Press Play to start audio narration.");
          }
        });
      return;
    }
    void generateAndPlayVakyam();
  }

  return (
    <section className="reading">
      <div ref={panelRef} className="player">
        {showResumeBanner && !playing && (
          <div className="player-banner" role="status">
            <span>Narration paused while you asked a question.</span>
            <button className="goldline" onClick={togglePlay}>
              <Play size={14} fill="currentColor" /> Resume narration
            </button>
          </div>
        )}
        <div className={"stage " + (hasVisual ? "visualmode " : !imgUrl ? "textmode" : "")}>
          {isLegacyArt && <span className="legacy-pill">Legacy draft art</span>}
          {hasVisual ? (
            <div className="sv-stage-wrap">
              <SubjectVisuals type={scene.visual_type!} data={scene.visual_data!} title={scene.title} />
            </div>
          ) : imgUrl ? (
            <Image
              unoptimized
              width={1344}
              height={756}
              src={imgUrl}
              alt={scene.alt_text || scene.title}
              onError={() => setBrokenImg((m) => ({ ...m, [scene.id]: true }))}
            />
          ) : (
            <div>
              <small>Illustration pending · Reading mode</small>
              <h2>{scene.title}</h2>
              <p>{activeCaption}</p>
            </div>
          )}
          {cc && (imgUrl || hasVisual) && (
            <div className="caption" aria-live="polite" style={{ whiteSpace: "pre-line" }}>
              <strong>
                {slideLabel} · {scene.title}
              </strong>
              {hasFormattedSlides ? scene.text : activeCaption}
            </div>
          )}
          <button
            className="primary ask"
            onClick={() => {
              pauseAudio(playing);
              setVideoOpen(false);
              if (document.fullscreenElement) void document.exitFullscreen();
              open(bookSubject, book.id);
            }}
          >
            <MessagesSquare size={16} /> Ask {subjectLabel}
          </button>
        </div>

        {effectiveAudioUrl && (
          <audio
            key={effectiveAudioUrl}
            ref={audioRef}
            preload="metadata"
            src={effectiveAudioUrl}
            onLoadedMetadata={(e) => setDurSec(e.currentTarget.duration || durSec)}
            onError={() => {
              setBrokenAudio((m) => ({ ...m, [scene.id]: true }));
              setPstate("media_error");
              setBeatIdx(-1);
              setNote("Audio unavailable for this scene. Read the transcript below and mark understood.");
            }}
            onPlay={() => setPstate("playing")}
            onPause={() => setPstate((p) => (p === "playing" ? "paused" : p))}
            onTimeUpdate={(e) => {
              const s = e.currentTarget.currentTime;
              setCurSec(s);
              syncCueFromMs(s * 1000);
            }}
            onEnded={(e) => {
              if (e.currentTarget === audioRef.current) handleEnded(activeToken);
            }}
          />
        )}
        {nextScene?.image && <link rel="prefetch" href={nextScene.image} />}

        <div className="seek-row">
          <input
            type="range"
            aria-label="Seek narration"
            min={0}
            max={Math.max(displayDurSec, 1)}
            step={0.1}
            disabled={!effectiveAudioUrl}
            value={Math.min(curSec, Math.max(displayDurSec, 1))}
            onChange={(e) => {
              const v = Number(e.target.value);
              setCurSec(v);
              if (audioRef.current) audioRef.current.currentTime = v;
              syncCueFromMs(v * 1000);
            }}
          />
          <span>
            {fmtTime(curSec)} / {fmtTime(displayDurSec)}
          </span>
        </div>

        <progress aria-label="Story progress" max={book.scenes.length} value={state.done.length} />

        <div className="controls row">
          <button disabled={i === 0} aria-label="Previous scene" onClick={() => goTo(i - 1, false)}>
            <ChevronLeft /> Back
          </button>
          <button className="primary" disabled={vakyamLoading} onClick={togglePlay} data-testid="slide-vakyam-play">
            {vakyamLoading ? <Loader2 size={16} className="animate-spin" /> : playing ? <Pause /> : <Play />}
            {vakyamLoading
              ? "Explaining…"
              : playing
              ? "Pause"
              : effectiveAudioUrl
              ? pstate === "autoplay_blocked"
                ? "Start story"
                : "Play"
              : "Explain"}
          </button>
          {effectiveAudioUrl && (
            <button
              aria-label="Replay scene"
              onClick={() => {
                const el = audioRef.current;
                if (!el) return;
                setVideoOpen(false);
                el.currentTime = 0;
                setCurSec(0);
                setBeatIdx(0);
                const tok = ++genRef.current;
                el.play()
                  .then(() => {
                    if (genRef.current === tok) setPstate("playing");
                  })
                  .catch(() => setPstate("autoplay_blocked"));
              }}
            >
              <RotateCcw />
            </button>
          )}
          {isLast && storyQuiz ? (
            <button
              type="button"
              className="primary"
              data-testid="enter-story-quiz-btn"
              onClick={openStoryQuiz}
              style={{
                background: "linear-gradient(180deg, #FFE38F 0%, #FFAD31 100%)",
                color: "#162135",
                borderColor: "#FFF3C1",
                fontWeight: 800,
              }}
            >
              {storyQuiz.locale === "en" ? "Start Quiz" : "प्रश्नमंजुषा"} <ChevronRight />
            </button>
          ) : (
            <button disabled={isLast} onClick={() => goTo(i + 1, false)}>
              Next <ChevronRight />
            </button>
          )}
          {bookSubject === "history" && (
            <select
              aria-label="Narrator persona voice"
              value={voicePersonaId}
              onChange={(e) => {
                pauseAudio(false);
                setVoicePersonaId(e.target.value);
              }}
            >
              {HISTORY_VOICE_OPTIONS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  Voice: {opt.label}
                </option>
              ))}
            </select>
          )}
          {bookSubject !== "history" && (
            <small title="Vakyam AI persona narrator voice">Voice: {voiceLabel}</small>
          )}
          {effectiveAudioUrl && (
            <>
              <label>
                <input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} /> Auto play
              </label>
              <select
                aria-label="Narration speed"
                value={speed}
                onChange={(e) => {
                  const r = Number(e.target.value);
                  setSpeed(r);
                  if (audioRef.current) audioRef.current.playbackRate = r;
                }}
              >
                {[0.75, 1, 1.25, 1.5].map((n) => (
                  <option key={n} value={n}>
                    {n}×
                  </option>
                ))}
              </select>
            </>
          )}
          <label title={hasHiAudio ? "Switch narration audio language" : "Hindi script available when present"}>
            <Volume2 size={15} />
            <select
              aria-label="Audio language"
              value={audioLang}
              onChange={(e) => {
                const v = e.target.value as "en" | "hi";
                if (v === "hi" && !hasHiAudio) {
                  setNote("Hindi narration is not available for this chapter.");
                  return;
                }
                pauseAudio(false);
                setAudioLang(v);
              }}
            >
              <option value="en">{isMarathiBook ? "MR audio" : "EN audio"}</option>
              <option value="hi" disabled={!hasHiAudio}>
                {hasHiAudio ? "HI audio" : "HI audio (pending)"}
              </option>
            </select>
          </label>
          <button aria-pressed={cc} aria-label="Toggle captions" onClick={() => setCc(!cc)}>
            <ClosedCaption />
          </button>
          <button
            aria-label="Fullscreen"
            onClick={() => (document.fullscreenElement ? document.exitFullscreen() : panelRef.current?.requestFullscreen())}
          >
            <Maximize />
          </button>
          <small className="push">
            Scene {i + 1} of {book.scenes.length}
          </small>
        </div>

        {showCheck && question && (
          <section className="tile">
            <h3>Quick check · Optional</h3>
            <p>{question.question}</p>
            <div className="row">
              {question.options.map((o) => (
                <button
                  key={o.id}
                  className="goldline"
                  onClick={async () => {
                    try {
                      const r = await api.request<{ correct: boolean; feedback: string }>(
                        url + "/check/" + question.id + "/" + o.id,
                        { method: "POST" }
                      );
                      setFeedback((r.correct ? "Correct! " : "Try again. ") + r.feedback);
                    } catch (e) {
                      setFeedback(String(e));
                    }
                  }}
                >
                  {o.text}
                </button>
              ))}
              <button
                onClick={() => {
                  setShowCheck(false);
                  if (!isLast) goTo(i + 1, auto);
                }}
              >
                {isLast ? "Close" : feedback ? "Continue" : "Skip"}
              </button>
            </div>
            <p role="status">{feedback}</p>
          </section>
        )}
      </div>

      <div className="row status">
        <span>
          Story progress: <strong>{state.done.length} / {book.scenes.length}</strong> understood · {state.visited.length} visited
        </span>
        <button
          className="goldline"
          onClick={() => {
            pauseAudio(false);
            saveProgress(scene, true);
            if (question) setShowCheck(true);
          }}
        >
          <Check size={16} />
          {state.done.includes(scene.id) ? (question ? "Optional check" : "Understood") : "Mark understood"}
        </button>
        <button className="primary push" disabled={quizLoading || !state.unlocked || !state.reviewed} onClick={startQuiz}>
          <Trophy size={17} /> Chapter test ({book.quiz_count ?? 10} Qs)
        </button>
      </div>

      {pstate === "story_finished" && !allDone && unfinishedIndices.length > 0 && (
        <div className="tile">
          <strong>Almost done! Finish these scenes to complete the story:</strong>
          <div className="unfinished-list">
            {unfinishedIndices.map((idx) => (
              <button key={book.scenes[idx].id} onClick={() => goTo(idx, false)}>
                Scene {idx + 1}: {book.scenes[idx].title}
              </button>
            ))}
          </div>
        </div>
      )}

      {pstate === "story_finished" && allDone && (
        <div className="tile">
          <strong>Story complete!</strong>{" "}
          {state.reviewed
            ? "You can now start the chapter test above."
            : "Chapter test is awaiting teacher review before release."}
        </div>
      )}

      {note && <p role="status">{note}</p>}

      <div className="strip" ref={stripRef}>
        {book.scenes.map((s, n) => (
          <button
            key={s.id}
            aria-label={"Scene " + (n + 1) + " " + s.title}
            title={s.title}
            aria-current={n === i ? "step" : undefined}
            onClick={() => goTo(n, false)}
          >
            {s.thumb ? <Image unoptimized width={240} height={135} loading="lazy" alt="" src={s.thumb} /> : <span>{s.title}</span>}
            <b>
              {n + 1}
              {state.done.includes(s.id) ? " ✓" : state.visited.includes(s.id) ? " •" : ""}
            </b>
          </button>
        ))}
      </div>

      <div className="tile" lang={isMarathi ? "mr" : undefined}>
        <h3>
          {slideLabel} &nbsp;&nbsp; {scene.title}
        </h3>
        {hasFormattedSlides ? (
          <div className="space-y-4">
            <p style={{ whiteSpace: "pre-line", lineHeight: 1.75 }}>{scene.text}</p>
            {question && (
              <div className="pt-3 border-t border-white/15 space-y-2.5">
                <p>
                  <strong>{question.question}</strong>
                </p>
                <div className="flex flex-col gap-2 items-start">
                  {question.options.map((o) => (
                    <button
                      key={o.id}
                      type="button"
                      className="goldline text-left"
                      onClick={async () => {
                        try {
                          const r = await api.request<{ correct: boolean; feedback: string }>(
                            url + "/check/" + question.id + "/" + o.id,
                            { method: "POST" }
                          );
                          const okPrefix = isMarathi ? "बरोबर! " : "Correct! ";
                          const retryPrefix = isMarathi ? "पुन्हा प्रयत्न करा. " : "Try again. ";
                          setFeedback((r.correct ? okPrefix : retryPrefix) + r.feedback);
                        } catch (e) {
                          setFeedback(String(e));
                        }
                      }}
                    >
                      {o.text}
                    </button>
                  ))}
                </div>
                {feedback && <p role="status">{feedback}</p>}
              </div>
            )}
            {isFormattedEnglish && (
              <a href={`/api/reader/book/${bookSubject}/${book.id}`} target="_blank" rel="noreferrer">
                Open textbook · printed pages {book.pages}
              </a>
            )}
          </div>
        ) : (
          <details>
            <summary>Transcript &amp; source reference (EN / HI script)</summary>
            <p>{scene.text}</p>
            {scene.narration_hi && (
              <div className="hindi-script" lang="hi">
                <small>Hindi script (audio track pending — English captions stay active during playback)</small>
                <p>{scene.narration_hi}</p>
              </div>
            )}
            <p>
              <small>{book.objective}</small>
            </p>
            <a href={`/api/reader/book/${bookSubject}/${book.id}`} target="_blank" rel="noreferrer">
              Open textbook · printed pages {book.pages}
            </a>
          </details>
        )}
        <small>
          {!state.reviewed
            ? "Chapter test awaiting teacher review (does not block story study)"
            : state.unlocked
            ? "Test unlocked · Retakes keep your best score"
            : `Complete all ${book.scenes.length} scenes to unlock the chapter test`}
        </small>
      </div>

      {book.video && /^[A-Za-z0-9_-]{11}$/.test(book.video.id) ? (
        <div className="tile">
          <button
            className="goldline"
            onClick={() => {
              pauseAudio(false);
              setVideoOpen(!videoOpen);
            }}
          >
            {videoOpen ? "Close optional video" : "Load optional video"} · {book.video.title} · {book.video.channel}
          </button>
          {videoOpen && (
            <iframe
              className="pdf"
              title={book.video.title}
              referrerPolicy="strict-origin-when-cross-origin"
              src={"https://www.youtube-nocookie.com/embed/" + book.video.id}
              allowFullScreen
            />
          )}
        </div>
      ) : (
        <small>Optional video awaiting teacher review</small>
      )}
    </section>
  );
}
