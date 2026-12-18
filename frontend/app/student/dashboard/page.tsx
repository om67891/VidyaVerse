"use client";

import React, { useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Clock, Layers, MessageSquare, Sparkles, FileCheck2 } from "lucide-react";
import Navbar from "@/components/Navbar";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";

interface DashboardData {
  subjects: Array<{ subject_id: string; name: string; cover_image: string; standard?: number; chapters_count: number }>;
  recent_conversations: Array<{
    conversation_id: string;
    subject_id: string;
    chapter_id?: string | null;
    chat_scope: string;
    persona_id: string;
    title: string;
    updated_at: string;
  }>;
  lesson_progress: Array<{ subject_id: string; chapter_id: string; completion_pct: number }>;
  objective_mastery: Array<{ subject_id: string; topic_id?: string; mastery_score: number; attempts_count: number; correct_count: number }>;
  revision_due_cards: Array<{ card_id: string; subject_id: string; term: string; definition: string }>;
  teacher_feedback: Array<{ feedback_id: string; faculty_name: string; subject_id?: string; message: string; created_at: string }>;
  announcements: Array<{ announcement_id: string; classroom_name: string; title: string; body: string }>;
  assigned_assessments: Array<{
    assessment_id: string;
    title: string;
    kind: string;
    subject_id: string;
    total_marks: number;
    duration_minutes: number;
    attempt_status?: string | null;
    final_score?: number | null;
  }>;
}

export default function StudentDashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [flippedCard, setFlippedCard] = useState<string | null>(null);

  const load = async () => {
    try {
      const res = await api.request<DashboardData>("/api/student/dashboard");
      setData(res);
    } catch {}
  };

  useEffect(() => {
    if (!user) return;
    let active = true;
    api
      .request<DashboardData>("/api/student/dashboard")
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  const reviewCard = async (cardId: string, quality: number) => {
    await api.reviewFlashcard(cardId, quality);
    load();
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6">
        {!authLoading && !user ? (
          <div className="max-w-md mx-auto bg-white border border-slate-200 rounded-2xl p-6 text-center space-y-4">
            <h1 className="text-xl font-bold text-slate-900">Student Learning Dashboard</h1>
            <p className="text-sm text-slate-600">Sign in as a student to track mastery, revision cards, assessments, and teacher feedback.</p>
            <Link href="/login" className="inline-block px-5 py-2.5 rounded-xl bg-amber-600 text-white text-sm font-semibold">
              Sign In
            </Link>
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h1 className="text-2xl font-extrabold text-slate-900">
                  Welcome back, {user?.display_name || "Student"}
                </h1>
                <p className="text-sm text-slate-600">
                  Your curriculum progress, revision schedule, and classroom assessments
                </p>
              </div>
              <Link
                href="/subjects"
                className="px-4 py-2 rounded-xl bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800"
              >
                Explore All 8 Subjects
              </Link>
            </div>

            <section aria-label="Textbook shelf">
              <h2 className="font-bold mb-3">My books · Maharashtra State Board</h2>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {data?.subjects.map(book => <Link key={book.subject_id} href={"/subjects/"+book.subject_id}
                  className="flex items-center gap-3 rounded-2xl border border-stone-200 bg-white p-3 hover:border-indigo-500 transition-colors">
                  <Image src={book.cover_image} width={56} height={74} unoptimized alt="" className="rounded-md object-cover h-16 w-11 sm:w-14 sm:h-20"/>
                  <span className="text-sm font-semibold leading-snug">{book.name}
                    <small className="block mt-1 text-slate-600">Std {book.standard} · {book.chapters_count} chapters</small></span>
                </Link>)}
              </div>
            </section>
            {data && (data.lesson_progress.length>0 || data.objective_mastery.length>0) && <section className="rounded-2xl border border-stone-200 bg-white p-5">
              <h2 className="font-bold mb-3">Revision & progress</h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-sm">
                {data.lesson_progress.map(row=><Link key={row.chapter_id} href={"/subjects/"+row.subject_id+"/chapters/"+row.chapter_id+"#revision"} className="grid gap-1 text-indigo-900">
                  {row.chapter_id.replaceAll("_"," ")} · {Math.round(row.completion_pct)}%
                  <progress value={row.completion_pct} max={100} className="w-full accent-indigo-600"/>
                </Link>)}
                {data.objective_mastery.map((m,i)=><div key={i}>{m.topic_id || m.subject_id} · {m.correct_count}/{m.attempts_count} correct</div>)}
              </div>
            </section>}
            {/* Assigned Assessments */}
            <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <FileCheck2 className="w-5 h-5 text-indigo-600" />
                Assigned Tests & Practice Assessments
              </h2>
              {!data || data.assigned_assessments.length === 0 ? (
                <p className="text-sm text-slate-500">No published classroom assessments assigned yet.</p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                  {data.assigned_assessments.map((ass) => (
                    <div key={ass.assessment_id} className="border border-slate-200 rounded-xl p-4 flex flex-col justify-between gap-3">
                      <div>
                        <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700">
                          {ass.subject_id} • {ass.kind.replace("_", " ")}
                        </span>
                        <h3 className="font-bold text-slate-900 mt-1.5 text-sm">{ass.title}</h3>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {ass.total_marks} marks • {ass.duration_minutes} mins
                        </p>
                      </div>
                      {ass.attempt_status === "released" ? (
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-emerald-700">
                            Score: {ass.final_score ?? 0}/{ass.total_marks}
                          </span>
                          <Link
                            href={`/student/assessments/${ass.assessment_id}`}
                            className="text-xs font-semibold text-indigo-600 hover:underline"
                          >
                            View Report
                          </Link>
                        </div>
                      ) : (
                        <Link
                          href={`/student/assessments/${ass.assessment_id}`}
                          className="text-center py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                        >
                          {ass.attempt_status === "in_progress" ? "Resume Attempt" : ass.attempt_status ? "Submitted (Pending Review)" : "Start Assessment"}
                        </Link>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Grid: Recent Conversations + Revision Flashcards */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <MessageSquare className="w-5 h-5 text-amber-600" />
                  Continue Where You Left Off
                </h2>
                {!data || data.recent_conversations.length === 0 ? (
                  <p className="text-sm text-slate-500">Start a subject or chapter chat to save your history here.</p>
                ) : (
                  <div className="space-y-2">
                    {data.recent_conversations.map((c) => {
                      const target = c.chapter_id
                        ? `/chat/${c.chapter_id}?conversationId=${c.conversation_id}`
                        : `/chat/subject/${c.subject_id}?conversationId=${c.conversation_id}`;
                      return (
                        <Link
                          key={c.conversation_id}
                          href={target}
                          className="block border border-slate-200 hover:border-amber-300 rounded-xl p-3 transition-colors"
                        >
                          <div className="flex items-center justify-between text-sm font-semibold text-slate-900">
                            <span className="truncate">{c.title}</span>
                            <span className="text-[11px] font-medium text-slate-500 shrink-0 ml-2">{c.persona_id}</span>
                          </div>
                          <div className="text-xs text-slate-500 mt-0.5">
                            {c.subject_id} • {c.chapter_id ? `Chapter ${c.chapter_id}` : "Subject-Wide"}
                          </div>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </section>

              <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Layers className="w-5 h-5 text-emerald-600" />
                  Spaced Revision Flashcards Due
                </h2>
                {!data || data.revision_due_cards.length === 0 ? (
                  <p className="text-sm text-slate-500">All flashcards caught up! Save glossary terms from chapters anytime.</p>
                ) : (
                  <div className="space-y-2.5">
                    {data.revision_due_cards.slice(0, 4).map((card) => {
                      const isFlipped = flippedCard === card.card_id;
                      return (
                        <div key={card.card_id} className="border border-slate-200 rounded-xl p-3 space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="text-sm font-bold text-slate-900">{card.term}</span>
                            <button
                              onClick={() => setFlippedCard(isFlipped ? null : card.card_id)}
                              className="text-xs font-semibold text-blue-600 cursor-pointer"
                            >
                              {isFlipped ? "Hide Definition" : "Reveal"}
                            </button>
                          </div>
                          {isFlipped && (
                            <>
                              <p className="text-xs text-slate-700 bg-slate-50 p-2 rounded">{card.definition}</p>
                              <div className="flex gap-2">
                                <button
                                  onClick={() => reviewCard(card.card_id, 2)}
                                  className="px-2.5 py-1 text-[11px] rounded bg-amber-100 text-amber-900 font-semibold cursor-pointer"
                                >
                                  Needs Practice
                                </button>
                                <button
                                  onClick={() => reviewCard(card.card_id, 5)}
                                  className="px-2.5 py-1 text-[11px] rounded bg-emerald-100 text-emerald-900 font-semibold cursor-pointer"
                                >
                                  Mastered
                                </button>
                              </div>
                            </>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>
            </div>

            {/* Teacher Feedback & Announcements */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-2">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-blue-600" />
                  Faculty Feedback & Practice Notes
                </h2>
                {!data || data.teacher_feedback.length === 0 ? (
                  <p className="text-sm text-slate-500">No feedback notes from your teachers yet.</p>
                ) : (
                  data.teacher_feedback.map((f) => (
                    <div key={f.feedback_id} className="border border-slate-200 rounded-xl p-3 text-xs space-y-1">
                      <div className="font-bold text-slate-900">{f.faculty_name}</div>
                      <p className="text-slate-700">{f.message}</p>
                    </div>
                  ))
                )}
              </section>

              <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-2">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Clock className="w-5 h-5 text-slate-600" />
                  Classroom Announcements
                </h2>
                {!data || data.announcements.length === 0 ? (
                  <p className="text-sm text-slate-500">No classroom announcements right now.</p>
                ) : (
                  data.announcements.map((a) => (
                    <div key={a.announcement_id} className="border border-slate-200 rounded-xl p-3 text-xs space-y-1">
                      <div className="font-bold text-slate-900">{a.title} <span className="font-normal text-slate-500">({a.classroom_name})</span></div>
                      <p className="text-slate-700">{a.body}</p>
                    </div>
                  ))
                )}
              </section>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
