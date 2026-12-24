"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Volume2,
  Pause,
  Play,
  RotateCcw,
  Square,
  Sparkles,
  Trophy,
  AlertCircle,
  Lock,
  Loader2,
} from "lucide-react";
import { api } from "@/lib/api";
import ChapterQuizRunner from "@/components/std4/ChapterQuizRunner";
import {
  clearActiveTtsStopper,
  fetchVakyamAudio,
  registerActiveTtsStopper,
  type VakyamPlayback,
} from "@/lib/vakyamTts";
import type {
  Std4Deck,
  Std4Progress,
  Std4QuizAttempt,
  Std4QuizResult,
  Std4Slide,
} from "@/types/contracts";

interface SlideDeckExperienceProps {
  subjectId: string;
  chapterId: string;
  chapterTitle: string;
  deck: Std4Deck;
  initialProgress: Std4Progress;
  stopSpeechSignal?: number;
  onProgressUpdated: (progress: Std4Progress) => void;
  onStartQuiz: () => Promise<void> | void;
  activeAttempt: Std4QuizAttempt | null;
  quizError?: string | null;
  onQuizCompleted: (result: Std4QuizResult) => void;
  lastQuizResult?: Std4QuizResult | null;
}

function roleLabel(role: string, slideNum: number): string {
  if (slideNum === 1 || role === "opening_hook") return "Story Opening";
  if (slideNum === 2 || role === "main_idea") return "Main Idea";
  if (slideNum === 8 || role === "prediction_activity") return "Think & Predict";
  if (slideNum === 9 || role === "daily_life") return "Everyday Link";
  if (slideNum === 10 || role === "recap") return "Recap";
  return `Scene ${slideNum - 2}`;
}

export default function SlideDeckExperience({
  subjectId,
  chapterId,
  chapterTitle,
  deck,
  initialProgress,
  stopSpeechSignal = 0,
  onProgressUpdated,
  onStartQuiz,
  activeAttempt,
  quizError,
  onQuizCompleted,
  lastQuizResult = null,
}: SlideDeckExperienceProps) {
  const slides = deck.slides;
  const [currentSlideNum, setCurrentSlideNum] = useState<number>(() => {
    const last = initialProgress?.last_slide_number || 1;
    return Math.min(10, Math.max(1, last));
  });
  const [navDir, setNavDir] = useState<"next" | "prev">("next");
  const [progress, setProgress] = useState<Std4Progress>(initialProgress);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(() =>
    typeof window !== "undefined" ? window.matchMedia("(prefers-reduced-motion: reduce)").matches : false
  );

  // Smooth stage switcher: "slides" | "quiz" | "result" (never unmounts result into blank quiz!)
  const [viewMode, setViewMode] = useState<"slides" | "quiz" | "result">(() =>
    activeAttempt ? "quiz" : "slides"
  );
  const [sessionResult, setSessionResult] = useState<Std4QuizResult | null>(null);
  const [prevHasAttempt, setPrevHasAttempt] = useState<boolean>(Boolean(activeAttempt));

  if (Boolean(activeAttempt) !== prevHasAttempt) {
    setPrevHasAttempt(Boolean(activeAttempt));
    if (activeAttempt) {
      setViewMode("quiz");
    }
  }

  // Read-aloud TTS state (strictly Vakyam AI, male voice default)
  const [ttsState, setTtsState] = useState<"idle" | "loading" | "playing" | "paused">("idle");
  const [ttsStopTick, setTtsStopTick] = useState<number>(stopSpeechSignal);
  const [voiceWarning, setVoiceWarning] = useState<string | null>(null);

  if (stopSpeechSignal !== ttsStopTick) {
    setTtsStopTick(stopSpeechSignal);
    setTtsState("idle");
  }

  const visibleStartMsRef = useRef<number | null>(null);
  const currentSlideRef = useRef<number>(currentSlideNum);
  const touchStartXRef = useRef<number | null>(null);
  const playbackRef = useRef<VakyamPlayback | null>(null);
  const ttsAbortRef = useRef<AbortController | null>(null);
  const ttsOwnerRef = useRef<object>({});
  const onProgressUpdatedRef = useRef(onProgressUpdated);

  useEffect(() => {
    currentSlideRef.current = currentSlideNum;
  }, [currentSlideNum]);

  useEffect(() => {
    onProgressUpdatedRef.current = onProgressUpdated;
  }, [onProgressUpdated]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => setPrefersReducedMotion(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const cancelSpeechHardware = useCallback(() => {
    if (ttsAbortRef.current) {
      ttsAbortRef.current.abort();
      ttsAbortRef.current = null;
    }
    if (playbackRef.current) {
      playbackRef.current.dispose();
      playbackRef.current = null;
    }
  }, []);

  const stopSpeech = useCallback(() => {
    cancelSpeechHardware();
    clearActiveTtsStopper(ttsOwnerRef.current);
    setTtsState("idle");
  }, [cancelSpeechHardware]);

  useEffect(() => {
    if (stopSpeechSignal > 0) {
      cancelSpeechHardware();
    }
  }, [stopSpeechSignal, cancelSpeechHardware]);

  useEffect(() => {
    return () => {
      cancelSpeechHardware();
    };
  }, [cancelSpeechHardware]);

  const flushSlideEvent = useCallback(
    async (slideNum: number, deltaSec: number) => {
      if (typeof document !== "undefined" && document.visibilityState !== "visible" && deltaSec === 0) {
        return;
      }
      try {
        const res = await api.recordSlideView(chapterId, {
          subject_id: subjectId,
          slide_number: slideNum,
          active_seconds_delta: Math.max(0, Math.min(60, Math.round(deltaSec))),
          deck_version: deck.version,
          client_event_id: crypto.randomUUID(),
        });
        setProgress(res.progress);
        onProgressUpdatedRef.current(res.progress);
      } catch {}
    },
    [chapterId, subjectId, deck.version]
  );

  // Stop speech cleanly ONLY when leaving the slide page or changing viewMode
  useEffect(() => {
    if (viewMode !== "slides") {
      cancelSpeechHardware();
    }
    return () => {
      cancelSpeechHardware();
    };
  }, [viewMode, cancelSpeechHardware]);

  useEffect(() => {
    if (viewMode !== "slides") return;

    if (typeof document !== "undefined" && document.visibilityState === "visible") {
      visibleStartMsRef.current = Date.now();
      void Promise.resolve().then(() => flushSlideEvent(currentSlideNum, 0));
    } else {
      visibleStartMsRef.current = null;
    }

    const flushElapsed = () => {
      if (visibleStartMsRef.current !== null) {
        const sec = Math.floor((Date.now() - visibleStartMsRef.current) / 1000);
        visibleStartMsRef.current = Date.now();
        if (sec > 0) {
          void flushSlideEvent(currentSlideRef.current, sec);
        }
      }
    };

    const onVisibility = () => {
      if (document.visibilityState === "hidden") {
        flushElapsed();
        visibleStartMsRef.current = null;
        stopSpeech();
      } else {
        visibleStartMsRef.current = Date.now();
        void flushSlideEvent(currentSlideRef.current, 0);
      }
    };

    const interval = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        flushElapsed();
      }
    }, 5000);

    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("pagehide", flushElapsed);

    return () => {
      flushElapsed();
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pagehide", flushElapsed);
    };
  }, [currentSlideNum, viewMode, flushSlideEvent, stopSpeech]);

  const activeSlide: Std4Slide =
    slides.find((s) => s.slide_number === currentSlideNum) || slides[0];

  const handleNavigateSlide = useCallback(
    (nextNum: number) => {
      if (nextNum < 1 || nextNum > 10 || nextNum === currentSlideRef.current) return;
      cancelSpeechHardware();
      setTtsState("idle");
      setVoiceWarning(null);
      setNavDir(nextNum > currentSlideRef.current ? "next" : "prev");
      setCurrentSlideNum(nextNum);
    },
    [cancelSpeechHardware]
  );

  // Keyboard arrow navigation when reading slides
  useEffect(() => {
    if (viewMode !== "slides") return;
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if (e.key === "ArrowRight") {
        e.preventDefault();
        handleNavigateSlide(currentSlideRef.current + 1);
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        handleNavigateSlide(currentSlideRef.current - 1);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleNavigateSlide, viewMode]);

  const handleReadAloud = async () => {
    if (!activeSlide) return;
    cancelSpeechHardware();
    registerActiveTtsStopper(ttsOwnerRef.current, stopSpeech);
    setVoiceWarning(null);

    const targetLang = activeSlide.language || (subjectId === "marathi" ? "mr" : "en");
    const spokenText = `${activeSlide.title}. ${activeSlide.body}${
      activeSlide.interaction_prompt && !activeSlide.interaction_prompt.startsWith("Kicker:")
        ? ` ${activeSlide.interaction_prompt}`
        : ""
    }`;

    const ac = new AbortController();
    ttsAbortRef.current = ac;
    setTtsState("loading");

    try {
      // Slides have no specific persona -> server routes to male voice strictly via Vakyam AI.
      const playback = await fetchVakyamAudio({
        text: spokenText,
        personaId: null,
        language: targetLang,
        signal: ac.signal,
      });
      if (ac.signal.aborted) {
        playback.dispose();
        return;
      }
      playbackRef.current = playback;
      playback.audio.onended = () => stopSpeech();
      playback.audio.onerror = () => {
        stopSpeech();
        setVoiceWarning("Audio playback failed in this browser.");
      };
      setTtsState("playing");
      await playback.audio.play();
    } catch (err) {
      if (ac.signal.aborted) return;
      stopSpeech();
      setVoiceWarning(
        err instanceof Error ? err.message : "Could not generate Vakyam AI audio."
      );
    } finally {
      if (ttsAbortRef.current === ac) ttsAbortRef.current = null;
    }
  };

  const handlePauseSpeech = () => {
    if (playbackRef.current) {
      playbackRef.current.audio.pause();
      setTtsState("paused");
    }
  };

  const handleResumeSpeech = () => {
    if (playbackRef.current) {
      void playbackRef.current.audio.play();
      setTtsState("playing");
    }
  };

  const triggerStartQuiz = async () => {
    stopSpeech();
    await onStartQuiz();
    setViewMode("quiz");
  };

  const viewedSet = new Set(progress.viewed_slide_numbers || []);
  const viewedCount = progress.viewed_count ?? viewedSet.size;
  const pct = Math.round(progress.completion_pct || 0);
  const missingSlides = progress.missing_slide_numbers || [];

  const vp = (activeSlide?.visual_payload || {}) as {
    kicker?: string;
    images?: string[];
    caption?: string;
  };
  const pptImages = Array.isArray(vp.images) ? vp.images : [];
  const effectiveResult = sessionResult || lastQuizResult;

  // ── QUIZ / CELEBRATION STAGE (Smoothly replaces carousel in exact same slot!) ──
  if (viewMode === "quiz" || viewMode === "result") {
    return (
      <section aria-label="Chapter Test Stage" className="bg-transparent space-y-4">
        <ChapterQuizRunner
          key={viewMode === "result" ? `res-${effectiveResult?.attempt_id}` : `att-${activeAttempt?.attempt_id || "none"}`}
          attempt={viewMode === "result" ? null : activeAttempt}
          initialResult={viewMode === "result" ? effectiveResult : null}
          onJumpToSlide={(sNum) => {
            setNavDir(sNum >= currentSlideNum ? "next" : "prev");
            setCurrentSlideNum(sNum);
            setViewMode("slides");
          }}
          onCompleted={(graded) => {
            setSessionResult(graded);
            setViewMode("result");
            onQuizCompleted(graded);
          }}
          onBackToSlides={() => setViewMode("slides")}
          onRetake={() => {
            setSessionResult(null);
            void triggerStartQuiz();
          }}
        />
      </section>
    );
  }

  // ── TRANSPARENT CAROUSEL STAGE ──
  return (
    <section
      aria-label="Interactive Lesson Carousel"
      data-testid="std4-slide-deck"
      className="bg-transparent space-y-5"
      onTouchStart={(e) => {
        touchStartXRef.current = e.touches[0]?.clientX ?? null;
      }}
      onTouchEnd={(e) => {
        if (touchStartXRef.current === null) return;
        const endX = e.changedTouches[0]?.clientX ?? touchStartXRef.current;
        const dx = endX - touchStartXRef.current;
        touchStartXRef.current = null;
        if (dx < -45) handleNavigateSlide(currentSlideNum + 1);
        else if (dx > 45) handleNavigateSlide(currentSlideNum - 1);
      }}
    >
      {/* Minimal Harmonized Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-1">
        <div className="flex flex-wrap items-center gap-2.5 text-xs font-semibold text-[#6E5F4E]">
          <span className="font-bold text-[#2A2118]">Slide {currentSlideNum} of 10</span>
          <span className="text-[#D4C3A3]">•</span>
          <span>{roleLabel(activeSlide?.role || "", currentSlideNum)}</span>
          <span
            data-testid="slide-progress-summary"
            className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold transition-colors ${
              progress.completed
                ? "bg-[#ECFDF5] text-[#047857]"
                : "bg-[#F3EFE6] text-[#5C4A33]"
            }`}
          >
            {viewedCount}/10 slides · {pct}% complete
          </span>
        </div>

        {/* Clean Speaker Button + Quick Actions */}
        <div className="flex items-center gap-2" aria-label="Read aloud controls">
          <button
            type="button"
            onClick={
              ttsState === "playing"
                ? handlePauseSpeech
                : ttsState === "paused"
                ? handleResumeSpeech
                : ttsState === "loading"
                ? stopSpeech
                : () => void handleReadAloud()
            }
            aria-label={
              ttsState === "playing"
                ? "Pause read aloud"
                : ttsState === "paused"
                ? "Resume read aloud"
                : ttsState === "loading"
                ? "Cancel audio loading"
                : "Read aloud"
            }
            title="Read aloud"
            className={`w-10 h-10 rounded-full flex items-center justify-center transition-all cursor-pointer shadow-xs ${
              ttsState === "playing" || ttsState === "loading"
                ? "bg-[#B45309] text-white scale-105 ring-4 ring-[#FCD34D]/40"
                : ttsState === "paused"
                ? "bg-[#047857] text-white"
                : "bg-[#FFFDF9]/90 text-[#5C4A33] hover:text-[#B45309] hover:scale-105"
            }`}
          >
            {ttsState === "loading" ? <Loader2 size={17} className="animate-spin" /> : ttsState === "playing" ? <Pause size={17} /> : ttsState === "paused" ? <Play size={17} /> : <Volume2 size={18} />}
          </button>

          {ttsState !== "idle" && (
            <>
              <button
                type="button"
                onClick={handleReadAloud}
                aria-label="Replay"
                title="Replay slide"
                className="w-9 h-9 rounded-full bg-[#FFFDF9]/90 hover:bg-white text-[#5C4A33] flex items-center justify-center shadow-xs cursor-pointer transition-transform hover:scale-105"
              >
                <RotateCcw size={15} />
              </button>
              <button
                type="button"
                onClick={stopSpeech}
                aria-label="Stop"
                title="Stop read aloud"
                className="w-9 h-9 rounded-full bg-[#FFFDF9]/90 hover:bg-[#FEF2F2] text-[#991B1B] flex items-center justify-center shadow-xs cursor-pointer transition-transform hover:scale-105"
              >
                <Square size={14} />
              </button>
            </>
          )}

          {progress.completed && effectiveResult && (
            <button
              type="button"
              onClick={() => setViewMode("result")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-[#ECFDF5] hover:bg-[#D1FAE5] text-[#047857] text-xs font-bold cursor-pointer transition-colors"
            >
              <Trophy size={13} />
              <span>Score: {effectiveResult.score}/10</span>
            </button>
          )}

          {progress.quiz_unlocked && (
            <button
              type="button"
              onClick={() => void triggerStartQuiz()}
              data-testid="start-quiz-button"
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-white text-xs font-bold cursor-pointer transition-all hover:scale-105 ${
                currentSlideNum === 10 && !progress.completed
                  ? "bg-[#B45309] hover:bg-[#92400E] animate-gentle-pulse"
                  : "bg-[#B45309] hover:bg-[#92400E] shadow-xs"
              }`}
            >
              <Trophy size={13} />
              <span>{progress.completed ? "Retake Test" : "Take Test"}</span>
            </button>
          )}
        </div>
      </div>

      {voiceWarning && (
        <div role="status" className="rounded-full bg-[#FEF3C7]/90 px-4 py-1.5 text-xs text-[#78350F] inline-flex items-center gap-2">
          <AlertCircle size={14} className="shrink-0 text-[#B45309]" />
          <span>{voiceWarning}</span>
        </div>
      )}

      {quizError && (
        <div role="alert" className="rounded-2xl bg-[#FEF2F2] px-4 py-2 text-xs text-[#991B1B]">
          {quizError}
        </div>
      )}

      {/* Main Transparent Carousel Stage */}
      <div className="relative bg-transparent min-h-[390px] flex items-center">
        {/* Left Floating Arrow */}
        <button
          type="button"
          disabled={currentSlideNum <= 1}
          onClick={() => handleNavigateSlide(currentSlideNum - 1)}
          aria-label="Previous slide"
          className="hidden sm:flex absolute -left-2 lg:-left-6 z-10 w-11 h-11 rounded-full bg-[#FFFDF9]/85 backdrop-blur-md shadow-md text-[#4A3B2C] hover:text-[#B45309] items-center justify-center hover:bg-white hover:scale-110 active:scale-95 disabled:opacity-25 disabled:pointer-events-none transition-all cursor-pointer"
        >
          <ChevronLeft size={22} />
        </button>

        {/* Animated Slide Content Surface */}
        <div
          key={`slide-${currentSlideNum}`}
          className={`w-full px-2 sm:px-10 py-3 bg-transparent ${
            prefersReducedMotion
              ? ""
              : navDir === "next"
              ? "animate-slide-next"
              : "animate-slide-prev"
          }`}
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            <div className="lg:col-span-6 space-y-4">
              {vp.kicker && (
                <span className="inline-block text-[11px] font-extrabold uppercase tracking-widest text-[#B45309]">
                  {vp.kicker}
                </span>
              )}

              <h2 className="text-2xl sm:text-4xl font-black text-[#2A2118] leading-tight tracking-tight">
                {activeSlide?.title}
              </h2>

              <div className="text-base sm:text-lg text-[#3D3126] leading-relaxed whitespace-pre-line font-medium">
                {activeSlide?.body}
              </div>

              {activeSlide?.interaction_prompt && !activeSlide.interaction_prompt.startsWith("Kicker:") && (
                <div className="rounded-2xl bg-[#FEF3C7]/65 backdrop-blur-xs px-4 py-3 inline-flex items-start gap-2.5">
                  <Sparkles size={16} className="text-[#B45309] shrink-0 mt-1" />
                  <p className="text-sm sm:text-base font-semibold text-[#78350F]">
                    {activeSlide.interaction_prompt}
                  </p>
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2 text-xs text-[#7D6C58] font-semibold pt-1">
                <span>{chapterTitle}</span>
                <span>·</span>
                <span>pp. {(activeSlide?.source_pages || [1]).join(", ")}</span>
              </div>
            </div>

            <div className="lg:col-span-6 flex justify-center">
              {pptImages.length > 0 ? (
                <div className={`grid gap-4 w-full ${pptImages.length > 1 ? "grid-cols-2" : "grid-cols-1"}`}>
                  {pptImages.map((imgUrl, idx) => (
                    <div
                      key={imgUrl}
                      className={`rounded-3xl overflow-hidden shadow-lg transition-transform duration-500 hover:scale-[1.02] ${
                        prefersReducedMotion ? "" : "animate-float-slow"
                      }`}
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={imgUrl}
                        alt={`${activeSlide?.title || "Slide"} visual ${idx + 1}`}
                        className="w-full h-auto max-h-[340px] object-contain mx-auto"
                      />
                    </div>
                  ))}
                </div>
              ) : (
                <div
                  className={`w-full max-w-sm rounded-3xl bg-gradient-to-br from-[#FEF3C7]/75 via-[#FFFDF9]/80 to-[#F3EFE6]/90 backdrop-blur-md p-8 text-center shadow-md space-y-3 ${
                    prefersReducedMotion ? "" : "animate-float-slow"
                  }`}
                >
                  <div className="text-5xl">
                    {subjectId === "history"
                      ? "🏰"
                      : subjectId === "mathematics"
                      ? "📐"
                      : subjectId === "marathi"
                      ? "🪷"
                      : subjectId === "evs1"
                      ? "🌱"
                      : "📖"}
                  </div>
                  <p className="text-sm font-bold text-[#3D3126]">
                    {String(vp.caption || activeSlide?.visual_hint || activeSlide?.title)}
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right Floating Arrow */}
        <button
          type="button"
          disabled={currentSlideNum >= 10}
          onClick={() => handleNavigateSlide(currentSlideNum + 1)}
          aria-label="Next slide"
          className="hidden sm:flex absolute -right-2 lg:-right-6 z-10 w-11 h-11 rounded-full bg-[#FFFDF9]/85 backdrop-blur-md shadow-md text-[#4A3B2C] hover:text-[#B45309] items-center justify-center hover:bg-white hover:scale-110 active:scale-95 disabled:opacity-25 disabled:pointer-events-none transition-all cursor-pointer"
        >
          <ChevronRight size={22} />
        </button>
      </div>

      {/* Bottom Simple Numbering Track + Smooth Slide-10 Test Invitation */}
      <div className="flex flex-col items-center gap-3.5 pt-1">
        <div className="flex items-center justify-center gap-1.5 sm:gap-2.5 flex-wrap" role="tablist" aria-label="Slide navigation">
          <button
            type="button"
            disabled={currentSlideNum <= 1}
            onClick={() => handleNavigateSlide(currentSlideNum - 1)}
            aria-label="Previous slide mobile"
            className="sm:hidden w-9 h-9 rounded-full bg-[#FFFDF9]/90 text-[#4A3B2C] flex items-center justify-center shadow-xs disabled:opacity-30"
          >
            <ChevronLeft size={18} />
          </button>

          {Array.from({ length: 10 }, (_, idx) => idx + 1).map((num) => {
            const isActive = num === currentSlideNum;
            const isViewed = viewedSet.has(num);
            return (
              <button
                key={num}
                type="button"
                role="tab"
                aria-selected={isActive}
                aria-label={`Slide ${num}${isViewed ? " (viewed)" : ""}`}
                onClick={() => handleNavigateSlide(num)}
                className={`h-8 rounded-full text-xs font-extrabold flex items-center justify-center transition-all duration-200 cursor-pointer ${
                  isActive
                    ? "w-9 bg-[#B45309] text-white shadow-sm scale-110"
                    : isViewed
                    ? "w-8 text-[#047857] bg-[#ECFDF5] hover:bg-[#D1FAE5]"
                    : "w-8 text-[#7D6C58] hover:text-[#2A2118] hover:bg-[#EAE2D2]/60"
                }`}
              >
                {num}
              </button>
            );
          })}

          <button
            type="button"
            disabled={currentSlideNum >= 10}
            onClick={() => handleNavigateSlide(currentSlideNum + 1)}
            aria-label="Next slide mobile"
            className="sm:hidden w-9 h-9 rounded-full bg-[#FFFDF9]/90 text-[#4A3B2C] flex items-center justify-center shadow-xs disabled:opacity-30"
          >
            <ChevronRight size={18} />
          </button>
        </div>

        {/* Smooth, calm invitation directly under Slide 10 when unlocked */}
        {currentSlideNum === 10 && progress.quiz_unlocked && (
          <div className="animate-stage-in flex flex-wrap items-center justify-center gap-3 rounded-full bg-[#FFFDF9]/90 backdrop-blur-md shadow-md px-5 py-2.5">
            <span className="text-xs sm:text-sm font-bold text-[#2A2118]">
              {progress.completed
                ? "You’ve finished this chapter! Ready to try again?"
                : "All 10 slides read! Ready for your quick test?"}
            </span>
            <button
              type="button"
              onClick={() => void triggerStartQuiz()}
              className="inline-flex items-center gap-1.5 px-5 py-2 rounded-full bg-[#B45309] hover:bg-[#92400E] text-white text-xs sm:text-sm font-extrabold cursor-pointer shadow-xs transition-transform hover:scale-105"
            >
              <span>{progress.completed ? "Retake Test" : "Start Test"}</span>
              <ChevronRight size={15} />
            </button>
          </div>
        )}

        {/* Calm skipped-slides hint on Slide 10 */}
        {currentSlideNum === 10 && !progress.quiz_unlocked && missingSlides.length > 0 && (
          <div
            role="status"
            data-testid="skipped-slides-warning"
            className="inline-flex flex-wrap items-center justify-center gap-2 rounded-full bg-[#FEF3C7]/85 px-4 py-2 text-xs text-[#78350F]"
          >
            <Lock size={13} className="text-[#B45309]" />
            <span>
              {viewedCount}/10 viewed ({pct}%) · Missing slides: {missingSlides.join(", ")}
            </span>
            <button
              type="button"
              onClick={() => handleNavigateSlide(missingSlides[0])}
              className="font-extrabold text-[#92400E] underline hover:text-[#2A2118] cursor-pointer"
            >
              Go to Slide {missingSlides[0]}
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
