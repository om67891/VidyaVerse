"use client";

import React, { Suspense, use, useEffect, useState } from "react";
import Link from "next/link";
import { Clock, CheckCircle2, ArrowLeft } from "lucide-react";
import Navbar from "@/components/Navbar";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";

interface ExamQuestion {
  question_id: string;
  position: number;
  question_type: string;
  marks: number;
  prompt_text: string;
  options?: string[];
}

function StudentAssessmentRunnerInner({
  params,
}: {
  params: Promise<{ assessmentId: string }>;
}) {
  const { assessmentId } = use(params);
  const { user } = useAuth();
  const [attempt, setAttempt] = useState<Record<string, unknown> | null>(null);
  const [answers, setAnswers] = useState<Record<string, Record<string, unknown>>>({});
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const [saveNote, setSaveNote] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    api
      .request<Record<string, unknown>>(`/api/student/assessments/${encodeURIComponent(assessmentId)}/start`)
      .then((res) => {
        setAttempt(res);
        setAnswers((res.answers as Record<string, Record<string, unknown>>) || {});
        if (res.server_deadline_at && res.status === "in_progress") {
          const ms = new Date(String(res.server_deadline_at)).getTime() - new Date(String(res.server_now)).getTime();
          setSecondsLeft(Math.max(0, Math.floor(ms / 1000)));
        }
      })
      .catch((e) => setErrorMsg(e instanceof Error ? e.message : "Could not load assessment."));
  }, [user, assessmentId]);

  useEffect(() => {
    if (secondsLeft === null || secondsLeft <= 0) return;
    const t = setInterval(() => setSecondsLeft((s) => (s && s > 0 ? s - 1 : 0)), 1000);
    return () => clearInterval(t);
  }, [secondsLeft]);

  const handleAnswerChange = async (questionId: string, ansPayload: Record<string, unknown>) => {
    setAnswers((prev) => ({ ...prev, [questionId]: ansPayload }));
    if (attempt?.attempt_id && attempt.status === "in_progress") {
      try {
        await api.request(`/api/student/assessments/attempts/${attempt.attempt_id}/autosave`, {
          method: "POST",
          body: JSON.stringify({ question_id: questionId, answer: ansPayload }),
        });
        setSaveNote("Autosaved");
      } catch {setSaveNote("Save failed. Check your connection.");}
    }
  };

  const handleSubmit = async () => {
    if (!attempt?.attempt_id) return;
    try {
    const res = await api.request<Record<string, unknown>>(`/api/student/assessments/attempts/${attempt.attempt_id}/submit`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    });
    setAttempt((prev) => (prev ? { ...prev, status: res.status } : prev));
    } catch(e){setErrorMsg(String(e))}
  };

  const questions = (attempt?.questions as ExamQuestion[]) || [];
  const isLocked = attempt && attempt.status !== "in_progress";

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="max-w-3xl mx-auto p-4 sm:p-6 space-y-5">
        <Link href="/student/dashboard" className="text-xs font-semibold text-indigo-600 inline-flex items-center gap-1 hover:underline">
          <ArrowLeft size={13} /> Back to Dashboard
        </Link>

        {errorMsg && <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-xl p-4 text-sm">{errorMsg}</div>}

        {attempt && (
          <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
              <div>
                <h1 className="text-xl font-bold text-slate-900">{String(attempt.title)}</h1>
                <p className="text-xs text-slate-500">
                  Max Marks: {String(attempt.max_score)} • Status: <strong className="uppercase">{String(attempt.status)}</strong>
                  {saveNote && attempt.status === "in_progress" ? ` • ${saveNote}` : ""}
                </p>
              </div>
              {attempt.status === "in_progress" && secondsLeft !== null && (
                <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 font-bold text-sm">
                  <Clock size={15} />
                  {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, "0")}
                </div>
              )}
              {attempt.status === "released" && (
                <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 font-bold text-sm">
                  <CheckCircle2 size={15} />
                  Final Score: {String(attempt.final_score)}/{String(attempt.max_score)}
                </div>
              )}
            </div>

            <div className="space-y-4">
              {questions.map((q) => {
                const cur = answers[q.question_id] || {};
                return (
                  <div key={q.question_id} className="border border-slate-200 rounded-xl p-4 space-y-2.5">
                    <div className="flex items-center justify-between text-xs text-slate-500">
                      <span className="font-bold text-slate-900">Question {q.position}</span>
                      <span>{q.marks} marks</span>
                    </div>
                    <p className="text-sm font-medium text-slate-900">{q.prompt_text}</p>

                    {attempt.status === "released" && (attempt.graded_answers as Record<string,unknown>[]).filter(a=>a.question_id===q.question_id).map(a=>
                      <div key={q.question_id} className="text-sm rounded-xl p-3 bg-emerald-50">Awarded {String(a.awarded_marks)}/{q.marks} · {String(a.rubric_feedback)}</div>)}
                    {q.question_type === "mcq" && Array.isArray(q.options) ? (
                      <div className="space-y-1.5">
                        {q.options.map((opt, idx) => (
                          <label key={idx} className="flex items-center gap-2 text-sm text-slate-800 cursor-pointer">
                            <input
                              type="radio"
                              name={q.question_id}
                              disabled={Boolean(isLocked)}
                              checked={Number(cur.selected_index) === idx}
                              onChange={() => handleAnswerChange(q.question_id, { selected_index: idx })}
                            />
                            <span>{opt}</span>
                          </label>
                        ))}
                      </div>
                    ) : q.question_type === "numeric" ? (
                      <input
                        type="number"
                        step="any"
                        disabled={Boolean(isLocked)}
                        value={String(cur.value ?? "")}
                        onChange={(e) => handleAnswerChange(q.question_id, { value: e.target.value })}
                        placeholder="Enter numeric value..."
                        className="border border-slate-300 rounded-lg px-3 py-2 text-sm w-48"
                      />
                    ) : (
                      <textarea
                        rows={3}
                        disabled={Boolean(isLocked)}
                        value={String(cur.text ?? "")}
                        onChange={(e) => handleAnswerChange(q.question_id, { text: e.target.value })}
                        placeholder="Write your answer..."
                        className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm"
                      />
                    )}
                  </div>
                );
              })}
            </div>

            {attempt.status === "in_progress" && (
              <button
                type="button"
                onClick={handleSubmit}
                className="w-full py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm cursor-pointer"
              >
                Submit Assessment (Final)
              </button>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default function StudentAssessmentRunnerPage({
  params,
}: {
  params: Promise<{ assessmentId: string }>;
}) {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading assessment...</div>}>
      <StudentAssessmentRunnerInner params={params} />
    </Suspense>
  );
}
