"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  AlertTriangle,
  Trophy,
  Sparkles,
  BookOpen,
  RotateCcw,
  ArrowLeft,
} from "lucide-react";
import { api } from "@/lib/api";
import { notifyQuizLockChanged } from "@/components/QuizLockBanner";
import CelebrationConfetti from "@/components/std4/CelebrationConfetti";
import type { Std4QuizAttempt, Std4QuizResult } from "@/types/contracts";

interface ChapterQuizRunnerProps {
  attempt: Std4QuizAttempt | null;
  initialResult?: Std4QuizResult | null;
  onJumpToSlide: (slideNum: number) => void;
  onCompleted: (result: Std4QuizResult) => void;
  onBackToSlides: () => void;
  onRetake?: () => void;
}

export default function ChapterQuizRunner({
  attempt,
  initialResult = null,
  onJumpToSlide,
  onCompleted,
  onBackToSlides,
  onRetake,
}: ChapterQuizRunnerProps) {
  const questions = attempt?.questions || [];
  const [answers, setAnswers] = useState<Record<string, number>>(() => attempt?.answers || {});
  const [qIndex, setQIndex] = useState<number>(0);
  const [reviewMode, setReviewMode] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<Std4QuizResult | null>(initialResult);
  const [burstKey, setBurstKey] = useState<number>(initialResult ? 1 : 0);

  const currentQ = questions[qIndex];
  const answeredCount = questions.filter((_, idx) => answers[String(idx)] !== undefined).length;

  const handleSelectOption = async (optIdx: number) => {
    if (!attempt || result || submitting) return;
    const key = String(qIndex);
    setAnswers((prev) => ({ ...prev, [key]: optIdx }));
    setSubmitError(null);
    try {
      await api.saveQuizAnswer(attempt.attempt_id, qIndex, optIdx);
    } catch {}
  };

  const handleSubmit = async () => {
    if (!attempt) return;
    if (answeredCount < 10) {
      setSubmitError(`Please answer all 10 questions (${answeredCount}/10 answered).`);
      return;
    }
    setSubmitting(true);
    setSubmitError(null);
    try {
      const graded = await api.submitChapterQuiz(
        attempt.attempt_id,
        answers,
        attempt.attempt_id
      );
      setResult(graded);
      setBurstKey((k) => k + 1);
      notifyQuizLockChanged({ locked: false });
      onCompleted(graded);
    } catch (e) {
      setSubmitError(
        e instanceof Error
          ? `${e.message} Your answers are safe — click Retry.`
          : "Could not save your score. Your answers are preserved — please Retry."
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (result) {
    const passed = result.score >= 5;
    return (
      <div
        aria-label="Quiz Celebration and Results"
        data-testid="std4-quiz-result"
        className="relative animate-stage-in rounded-3xl bg-[#FFFDF9]/90 backdrop-blur-xl shadow-xl p-6 sm:p-9 space-y-6 overflow-hidden"
      >
        <CelebrationConfetti key={burstKey} />

        <div className="relative z-10 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="animate-trophy-bounce w-16 h-16 rounded-full bg-gradient-to-br from-[#D97706] via-[#F59E0B] to-[#059669] text-white flex items-center justify-center shadow-lg shrink-0">
              {passed ? <Trophy size={30} /> : <Sparkles size={30} />}
            </div>
            <div className="space-y-0.5">
              <p className="text-xs font-extrabold uppercase tracking-wider text-[#B45309]">
                {passed ? "Celebration · Passed!" : "Great Effort!"}
              </p>
              <h3 className="text-2xl sm:text-3xl font-black text-[#2A2118] tracking-tight">
                {passed ? "Hurray! Well Done!" : "Chapter Completed!"}
              </h3>
              <p className="text-sm font-semibold text-[#6E5F4E]">
                Score <strong className="text-[#047857]">{result.score} / {result.max_score}</strong> · Completed 100% · Chat unlocked
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {onRetake && (
              <button
                type="button"
                onClick={onRetake}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#F3EFE6] hover:bg-[#EAE2D2] text-[#2A2118] text-xs font-bold cursor-pointer transition-colors"
              >
                <RotateCcw size={14} />
                <span>Retake</span>
              </button>
            )}
            <button
              type="button"
              onClick={onBackToSlides}
              className="inline-flex items-center gap-1.5 px-5 py-2 rounded-full bg-[#B45309] hover:bg-[#92400E] text-white text-xs font-bold cursor-pointer shadow-xs transition-colors"
            >
              <ArrowLeft size={14} />
              <span>Back to Slides</span>
            </button>
          </div>
        </div>

        <div className="relative z-10 grid gap-3">
          {result.review.map((item) => (
            <div
              key={item.question_id}
              className={`rounded-2xl px-5 py-4 space-y-1.5 transition-colors ${
                item.is_correct ? "bg-[#ECFDF5]/85" : "bg-[#FEF3C7]/65"
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="text-sm font-bold text-[#2A2118] flex-1">
                  {item.question_number}. {item.prompt}
                </p>
                <button
                  type="button"
                  onClick={() => onJumpToSlide(item.slide_number)}
                  className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#FFFDF9] text-xs font-bold text-[#78350F] hover:bg-[#FDE68A]/50 shadow-2xs cursor-pointer shrink-0 transition-colors"
                >
                  <BookOpen size={12} />
                  <span>Slide {item.slide_number}</span>
                </button>
              </div>
              <div className="text-xs space-y-0.5 text-[#5C4A33]">
                <p>
                  Your answer:{" "}
                  <strong className={item.is_correct ? "text-[#047857]" : "text-[#B45309]"}>
                    {item.selected_index !== null ? item.options[item.selected_index] : "—"}
                  </strong>
                  {!item.is_correct && (
                    <span className="ml-2">
                      · Correct: <strong className="text-[#047857]">{item.options[item.correct_index]}</strong>
                    </span>
                  )}
                </p>
                <p className="text-[#6E5F4E]">{item.explanation}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div
      aria-label="Chapter Quiz"
      data-testid="std4-quiz-runner"
      className="animate-stage-in rounded-3xl bg-[#FFFDF9]/88 backdrop-blur-xl shadow-lg p-6 sm:p-9 space-y-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-[11px] font-extrabold uppercase tracking-widest text-[#B45309]">
            {reviewMode ? "Review Your Answers" : `Question ${qIndex + 1} of 10`}
          </span>
          <h3 className="text-xl sm:text-2xl font-black text-[#2A2118] tracking-tight">
            Chapter Test · <span className="text-[#6E5F4E] font-bold">{answeredCount}/10</span>
          </h3>
        </div>

        <button
          type="button"
          onClick={() => setReviewMode((v) => !v)}
          className="px-4 py-2 rounded-full bg-[#F3EFE6] hover:bg-[#EAE2D2] text-xs font-bold text-[#2A2118] cursor-pointer min-h-[36px] transition-colors"
        >
          {reviewMode ? "Back to Question" : "Review All"}
        </button>
      </div>

      {/* Minimal dot progress */}
      <div className="flex items-center justify-center gap-2">
        {questions.map((q, idx) => {
          const isCur = !reviewMode && idx === qIndex;
          const isAns = answers[String(idx)] !== undefined;
          return (
            <button
              key={q.question_id}
              type="button"
              onClick={() => {
                setReviewMode(false);
                setQIndex(idx);
              }}
              aria-label={`Question ${idx + 1}`}
              className={`h-2.5 rounded-full transition-all duration-300 cursor-pointer ${
                isCur
                  ? "w-8 bg-[#B45309]"
                  : isAns
                  ? "w-2.5 bg-[#059669]"
                  : "w-2.5 bg-[#DDD4C1] hover:bg-[#C7BBA2]"
              }`}
            />
          );
        })}
      </div>

      {reviewMode ? (
        <div className="animate-question-glide space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {questions.map((q, idx) => {
              const sel = answers[String(idx)];
              const hasAns = sel !== undefined;
              return (
                <button
                  key={q.question_id}
                  type="button"
                  onClick={() => {
                    setQIndex(idx);
                    setReviewMode(false);
                  }}
                  className={`p-3.5 rounded-2xl text-left space-y-1 cursor-pointer transition-colors ${
                    hasAns ? "bg-[#F3EFE6]/90 hover:bg-[#EAE2D2]" : "bg-[#FEF3C7]/85 hover:bg-[#FDE68A]/70"
                  }`}
                >
                  <p className="text-xs font-extrabold text-[#2A2118]">
                    Q{idx + 1} · {hasAns ? "Answered" : "Needs answer"}
                  </p>
                  <p className="text-xs text-[#6E5F4E] line-clamp-1">{q.prompt}</p>
                </button>
              );
            })}
          </div>

          {submitError && (
            <div role="alert" className="rounded-2xl bg-[#FEF2F2] px-4 py-2.5 text-xs text-[#991B1B] flex items-center gap-2">
              <AlertTriangle size={15} />
              <span>{submitError}</span>
            </div>
          )}

          <button
            type="button"
            disabled={submitting || answeredCount < 10}
            onClick={handleSubmit}
            className="w-full py-3.5 rounded-full bg-[#047857] hover:bg-[#065F46] text-white font-extrabold text-sm cursor-pointer disabled:opacity-45 min-h-[48px] flex items-center justify-center gap-2 shadow-md transition-all"
          >
            {submitError ? <RotateCcw size={16} /> : <CheckCircle2 size={18} />}
            <span>{submitting ? "Checking your answers..." : submitError ? "Retry Submit" : "Finish & Celebrate"}</span>
          </button>
        </div>
      ) : (
        <div key={`q-${qIndex}`} className="animate-question-glide space-y-5">
          <p className="text-lg sm:text-xl font-bold text-[#2A2118] leading-snug">{currentQ?.prompt}</p>

          <div className="grid grid-cols-1 gap-2.5">
            {(currentQ?.options || []).map((opt, idx) => {
              const selected = answers[String(qIndex)] === idx;
              return (
                <button
                  key={idx}
                  type="button"
                  onClick={() => void handleSelectOption(idx)}
                  className={`w-full text-left px-5 py-3.5 rounded-2xl text-sm sm:text-base font-semibold transition-all duration-200 cursor-pointer min-h-[52px] flex items-center gap-3.5 ${
                    selected
                      ? "bg-[#B45309] text-white shadow-md translate-x-1"
                      : "bg-[#F3EFE6]/85 hover:bg-[#EAE2D2] text-[#2A2118]"
                  }`}
                >
                  <span
                    className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-extrabold shrink-0 transition-colors ${
                      selected
                        ? "bg-white/25 text-white"
                        : "bg-[#FFFDF9] text-[#6E5F4E] shadow-2xs"
                    }`}
                  >
                    {String.fromCharCode(65 + idx)}
                  </span>
                  <span>{opt}</span>
                </button>
              );
            })}
          </div>

          {submitError && (
            <div role="alert" className="rounded-2xl bg-[#FEF2F2] px-4 py-2.5 text-xs text-[#991B1B] flex items-center gap-2">
              <AlertTriangle size={15} />
              <span>{submitError}</span>
            </div>
          )}

          <div className="flex items-center justify-between gap-3 pt-2">
            <button
              type="button"
              disabled={qIndex <= 0}
              onClick={() => setQIndex((i) => Math.max(0, i - 1))}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-full bg-[#F3EFE6] hover:bg-[#EAE2D2] text-sm font-bold text-[#2A2118] disabled:opacity-35 cursor-pointer min-h-[44px] transition-colors"
            >
              <ChevronLeft size={16} />
              <span>Back</span>
            </button>

            {qIndex < 9 ? (
              <button
                type="button"
                onClick={() => setQIndex((i) => Math.min(9, i + 1))}
                className="inline-flex items-center gap-1.5 px-6 py-2.5 rounded-full bg-[#B45309] hover:bg-[#92400E] text-white text-sm font-bold cursor-pointer min-h-[44px] transition-colors shadow-xs"
              >
                <span>Next</span>
                <ChevronRight size={16} />
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setReviewMode(true)}
                className="inline-flex items-center gap-1.5 px-6 py-2.5 rounded-full bg-[#047857] hover:bg-[#065F46] text-white text-sm font-extrabold cursor-pointer min-h-[44px] transition-colors shadow-md"
              >
                <span>Review & Finish</span>
                <ChevronRight size={16} />
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
