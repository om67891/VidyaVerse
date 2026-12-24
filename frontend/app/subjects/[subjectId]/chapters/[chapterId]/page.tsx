"use client";

import { useCallback, useEffect, useState, Suspense } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, MessageCircle } from "lucide-react";
import Navbar from "@/components/Navbar";
import QuizLockBanner, { notifyQuizLockChanged, useQuizChatLock } from "@/components/QuizLockBanner";
import SlideDeckExperience from "@/components/std4/SlideDeckExperience";
import VideoPlayerSection from "@/components/std4/VideoPlayerSection";
import PersonaSelectionModal from "@/components/personas/PersonaSelectionModal";
import { useAuth } from "@/components/auth/AuthContext";
import { ApiError, api } from "@/lib/api";
import type {
  Std4ChapterExperienceResponse,
  Std4QuizAttempt,
} from "@/types/contracts";

function ChapterExperienceContent() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawSubjectId = (params.subjectId as string) || "history";
  const subjectId =
    rawSubjectId.toLowerCase() === "evs" || rawSubjectId.toLowerCase() === "environmental_studies"
      ? "evs1"
      : rawSubjectId;
  const chapterId = (params.chapterId as string) || "";
  const quizParam = searchParams.get("quiz");

  const { user, loading: authLoading } = useAuth();
  const { quizLock, setQuizLock } = useQuizChatLock();

  const [exp, setExp] = useState<Std4ChapterExperienceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeAttempt, setActiveAttempt] = useState<Std4QuizAttempt | null>(null);
  const [quizError, setQuizError] = useState<string | null>(null);
  const [stopSpeechTick, setStopSpeechTick] = useState(0);
  const [personaModalOpen, setPersonaModalOpen] = useState(false);

  const handleBeforeVideoPlay = useCallback(() => {
    setStopSpeechTick((t) => t + 1);
  }, []);

  const handleProgressUpdated = useCallback((prog: Std4ChapterExperienceResponse["progress"]) => {
    setExp((prev) => (prev ? { ...prev, progress: prog } : prev));
  }, []);

  useEffect(() => {
    if (authLoading || !user || !chapterId) return;
    let active = true;
    api
      .getChapterExperience(subjectId, chapterId)
      .then(async (data) => {
        if (!active) return;
        setExp(data);
        setError(null);
        if (data.active_quiz_attempt) {
          setActiveAttempt(data.active_quiz_attempt);
        } else if (
          quizParam === "active" &&
          data.quiz_lock?.locked &&
          data.quiz_lock.chapter_id === data.chapter.chapter_id
        ) {
          const started = await api.startChapterQuiz(data.chapter.chapter_id, data.subject.subject_id);
          if (active) setActiveAttempt(started.attempt);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Could not load Standard IV chapter experience.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [authLoading, user, subjectId, chapterId, quizParam]);

  const handleStartOrResumeQuiz = async () => {
    if (!exp) return;
    setQuizError(null);
    setStopSpeechTick((t) => t + 1);
    try {
      const res = await api.startChapterQuiz(exp.chapter.chapter_id, exp.subject.subject_id);
      setActiveAttempt(res.attempt);
      if (res.quiz_lock?.locked) {
        setQuizLock(res.quiz_lock);
        notifyQuizLockChanged(res.quiz_lock);
      }
    } catch (err) {
      setQuizError(err instanceof Error ? err.message : "Could not start test yet.");
    }
  };

  const handleAskWholeBookHistory = async () => {
    if (!exp || quizLock?.locked) return;
    try {
      const conv = await api.openWholeBookHistoryThread(exp.chapter.chapter_id);
      router.push(
        `/chat/subject/history?persona=${encodeURIComponent(conv.persona_id || "shivaji_maharaj")}&conversationId=${encodeURIComponent(conv.conversation_id)}&launchChapterId=${encodeURIComponent(exp.chapter.chapter_id)}`
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 423 && err.quiz_lock) {
        setQuizLock(err.quiz_lock);
      } else {
        setQuizError(err instanceof Error ? err.message : "Could not open chat.");
      }
    }
  };

  if (!authLoading && !user) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] to-[#F3ECE0] flex flex-col font-sans">
        <Navbar />
        <main className="flex-1 flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-[#FFFDF9]/90 rounded-3xl p-7 text-center space-y-4 shadow-lg">
            <h1 className="text-xl font-bold text-[#2A2118]">Sign In Required</h1>
            <p className="text-sm text-[#6E5F4E]">
              Sign in with your student account to explore slides, listen aloud, and take chapter tests.
            </p>
            <Link href="/login" className="inline-block px-6 py-2.5 rounded-full bg-[#B45309] text-white text-sm font-semibold">
              Sign In
            </Link>
          </div>
        </main>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] to-[#F3ECE0] flex flex-col font-sans">
        <Navbar />
        <div className="flex-1 flex items-center justify-center p-8">
          <div className="text-center space-y-3">
            <div className="w-10 h-10 border-4 border-[#B45309] border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-sm font-semibold text-[#6E5F4E]">Loading Interactive Slides...</p>
          </div>
        </div>
      </div>
    );
  }

  if (error || !exp) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] to-[#F3ECE0] flex flex-col font-sans">
        <Navbar />
        <div className="flex-1 max-w-xl mx-auto px-4 py-16 text-center space-y-4">
          <h2 className="text-xl font-bold text-[#2A2118]">Chapter Not Found</h2>
          <p className="text-sm text-[#6E5F4E]">{error || "Could not resolve chapter metadata."}</p>
          <Link
            href={`/subjects/${subjectId}`}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#B45309] text-white font-semibold text-sm hover:bg-[#92400E]"
          >
            <ArrowLeft size={16} /> Return to Subject
          </Link>
        </div>
      </div>
    );
  }

  const isHistory = exp.subject.subject_id === "history";
  const effectiveLock = quizLock?.locked ? quizLock : exp.quiz_lock?.locked ? exp.quiz_lock : null;
  const lockedOnAnotherChapter =
    Boolean(effectiveLock?.locked) && effectiveLock?.chapter_id !== exp.chapter.chapter_id;

  return (
    <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0] flex flex-col font-sans">
      <Navbar />

      <main className="flex-1 max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 w-full space-y-7">
        {/* Unified Warm Header Strip */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-xs font-semibold text-[#7D6C58]">
              <Link href="/student/dashboard" className="hover:text-[#B45309] transition-colors">
                Dashboard
              </Link>
              <span>/</span>
              <Link href={`/subjects/${exp.subject.subject_id}`} className="hover:text-[#B45309] transition-colors">
                {exp.subject.name}
              </Link>
              <span>/</span>
              <span className="text-[#2A2118] font-bold">Chapter {exp.chapter.chapter_number}</span>
            </div>
            <h1 className="text-xl sm:text-2xl font-black text-[#2A2118] tracking-tight">
              {exp.chapter.title}
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {isHistory ? (
              <button
                type="button"
                disabled={Boolean(effectiveLock?.locked)}
                onClick={handleAskWholeBookHistory}
                className="py-2 px-5 rounded-full font-bold text-xs sm:text-sm bg-[#B45309] hover:bg-[#92400E] text-white shadow-xs flex items-center gap-1.5 cursor-pointer disabled:opacity-45 transition-all"
              >
                <MessageCircle size={15} />
                <span>Ask about any History chapter</span>
              </button>
            ) : (
              <button
                type="button"
                disabled={Boolean(effectiveLock?.locked)}
                onClick={() => setPersonaModalOpen(true)}
                className="py-2 px-5 rounded-full font-bold text-xs sm:text-sm bg-[#B45309] hover:bg-[#92400E] text-white shadow-xs flex items-center gap-1.5 cursor-pointer disabled:opacity-45 transition-all"
              >
                <MessageCircle size={15} />
                <span>Ask Chapter Tutor</span>
              </button>
            )}
          </div>
        </div>

        {/* Only show QuizLockBanner when locked on a different chapter (avoids harsh duplicate bar over the active quiz itself) */}
        {lockedOnAnotherChapter && <QuizLockBanner lock={effectiveLock} />}

        {/* Smooth Transparent Carousel -> Quiz -> Celebration Stage */}
        {exp.deck ? (
          <SlideDeckExperience
            subjectId={exp.subject.subject_id}
            chapterId={exp.chapter.chapter_id}
            chapterTitle={exp.chapter.title}
            deck={exp.deck}
            initialProgress={exp.progress}
            stopSpeechSignal={stopSpeechTick}
            activeAttempt={activeAttempt}
            lastQuizResult={exp.last_quiz_result}
            quizError={quizError}
            onProgressUpdated={handleProgressUpdated}
            onStartQuiz={handleStartOrResumeQuiz}
            onQuizCompleted={(graded) => {
              setQuizLock(null);
              setActiveAttempt(null);
              setExp((prev) =>
                prev
                  ? {
                      ...prev,
                      last_quiz_result: graded,
                      quiz_lock: { locked: false },
                      progress: {
                        ...prev.progress,
                        completion_pct: 100,
                        completed: true,
                        last_score: graded.score,
                      },
                    }
                  : prev
              );
            }}
          />
        ) : (
          <section className="rounded-3xl bg-[#FFFDF9]/75 backdrop-blur-sm p-6 space-y-2">
            <h2 className="text-lg font-extrabold text-[#2A2118]">
              Chapter Study Guide ({exp.subject.name})
            </h2>
            <p className="text-sm text-[#6E5F4E]">
              Interactive 10-slide carousels and tests are currently active for{" "}
              <strong>History (EVS 2)</strong> only. Use <strong>Ask Chapter Tutor</strong> above anytime!
            </p>
          </section>
        )}

        {/* Harmonized Optional Video Section */}
        <VideoPlayerSection
          key={exp.chapter.chapter_id}
          subjectId={exp.subject.subject_id}
          chapterId={exp.chapter.chapter_id}
          initialVideo={exp.video}
          onBeforePlay={handleBeforeVideoPlay}
        />
      </main>

      <PersonaSelectionModal
        isOpen={personaModalOpen}
        onClose={() => setPersonaModalOpen(false)}
        subjectId={exp.subject.subject_id}
        subjectName={exp.subject.name}
        chapterId={exp.chapter.chapter_id}
        chapterTitle={exp.chapter.title}
        onSelectPersona={(pid) => {
          router.push(`/chat/${exp.chapter.chapter_id}?persona=${pid}&subject=${exp.subject.subject_id}`);
        }}
      />
    </div>
  );
}

export default function ChapterOverviewPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-[#6E5F4E]">Loading Interactive Slides...</div>}>
      <ChapterExperienceContent />
    </Suspense>
  );
}
