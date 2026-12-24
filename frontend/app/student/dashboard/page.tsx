"use client";

import React, { useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Clock, FileCheck2, MessageSquare, Sparkles } from "lucide-react";
import Navbar from "@/components/Navbar";
import QuizLockBanner, { useQuizChatLock } from "@/components/QuizLockBanner";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";

interface DashboardData {
  subjects: Array<{
    subject_id: string;
    name: string;
    cover_image: string;
    standard?: number;
    chapters_count: number;
    completed_chapters?: number;
    overall_pct?: number;
  }>;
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
  teacher_feedback: Array<{ feedback_id: string; faculty_name: string; subject_id?: string; message: string; created_at: string }>;
  announcements: Array<{ announcement_id: string; classroom_name: string; title: string; body: string; created_at?: string }>;
  assigned_assessments: Array<{
    assessment_id: string;
    title: string;
    kind: string;
    subject_id: string;
    total_marks: number;
    duration_minutes: number;
    due_at?: string | null;
    attempt_status?: string | null;
    final_score?: number | null;
  }>;
}

export default function StudentDashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const { quizLock } = useQuizChatLock();
  const [data, setData] = useState<DashboardData | null>(null);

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

  // Show ONLY currently active or recently used subjects
  const activeSubjectIds = new Set<string>();
  for (const c of data?.recent_conversations || []) {
    activeSubjectIds.add(c.subject_id.toLowerCase());
  }
  for (const lp of data?.lesson_progress || []) {
    if ((lp.completion_pct ?? 0) > 0) activeSubjectIds.add(lp.subject_id.toLowerCase());
  }
  for (const s of data?.subjects || []) {
    if ((s.completed_chapters ?? 0) > 0 || (s.overall_pct ?? 0) > 0) {
      activeSubjectIds.add(s.subject_id.toLowerCase());
    }
  }
  const activeSubjects = (data?.subjects || []).filter((s) =>
    activeSubjectIds.has(s.subject_id.toLowerCase())
  );

  // Show ONLY currently active (in_progress) or most recently worked test
  const activeOrRecentTests = (data?.assigned_assessments || []).filter(
    (a) => a.attempt_status === "in_progress" || Boolean(a.attempt_status)
  ).slice(0, 3);

  return (
    <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0] flex flex-col">
      <Navbar />

      {!authLoading && !user ? (
        <main className="flex-1 flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-[#FFFDF9] border border-[#E7DEC8] rounded-3xl p-7 text-center space-y-4 shadow-sm">
            <h1 className="text-xl font-bold text-[#2A2118]">Student Dashboard</h1>
            <p className="text-sm text-[#6E5F4E]">
              Sign in as a student to access your active subjects, tests, and teacher notes.
            </p>
            <Link
              href="/login"
              className="inline-block px-6 py-2.5 rounded-xl bg-[#B45309] hover:bg-[#92400E] text-white text-sm font-bold"
            >
              Sign In
            </Link>
          </div>
        </main>
      ) : (
        <main className="flex-1 min-w-0 w-full max-w-6xl mx-auto p-4 sm:p-6 lg:p-8 space-y-7">
          <QuizLockBanner lock={quizLock} />

          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl font-extrabold text-[#2A2118] tracking-tight">
                Welcome back, {user?.display_name || "Student"}
              </h1>
              <p className="text-sm text-[#6E5F4E]">
                Your active subjects and recent tests at a glance
              </p>
            </div>
            <Link
              href="/subjects"
              className="px-4 py-2 rounded-xl bg-[#B45309] hover:bg-[#92400E] text-white text-sm font-bold shadow-xs transition-colors"
            >
              Browse Subjects
            </Link>
          </div>

          {/* Active / Recently Used Subjects & Tests */}
          <section aria-label="Active and recent activity" className="space-y-4" data-testid="active-recent-section">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-extrabold text-[#2A2118]">
                Active & Recently Used
              </h2>
              <Link href="/student/tests" className="text-xs font-bold text-[#B45309] hover:underline inline-flex items-center gap-1">
                <span>All Tests & Work</span>
                <ArrowRight size={13} />
              </Link>
            </div>

            {activeSubjects.length === 0 && activeOrRecentTests.length === 0 ? (
              <div className="bg-[#FFFDF9] border border-[#E7DEC8] rounded-2xl p-6 text-center space-y-3">
                <p className="text-sm font-semibold text-[#2A2118]">No active subjects or tests yet.</p>
                <p className="text-xs text-[#6E5F4E]">
                  Start a subject or open Tests & Work from the sidebar to see your recent activity here.
                </p>
                <div className="flex flex-wrap justify-center gap-2.5 pt-1">
                  <Link href="/subjects" className="px-4 py-2 rounded-xl bg-[#B45309] text-white text-xs font-bold">
                    Open Subjects
                  </Link>
                  <Link href="/student/tests" className="px-4 py-2 rounded-xl bg-[#F3EFE6] text-[#2A2118] border border-[#E7DEC8] text-xs font-bold">
                    View Tests & Work
                  </Link>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 auto-rows-fr">
                {activeSubjects.map((book) => {
                  const completed = book.completed_chapters ?? 0;
                  const total = book.chapters_count;
                  const pct = total > 0 ? Math.round((completed / total) * 100) : 0;
                  return (
                    <Link
                      key={book.subject_id}
                      href={"/subjects/" + book.subject_id}
                      data-testid={`active-subject-${book.subject_id}`}
                      className="h-full flex flex-col justify-between gap-3 rounded-2xl border border-[#E7DEC8] bg-[#FFFDF9] p-3.5 hover:border-[#D97706] hover:shadow-md transition-all"
                    >
                      <div className="space-y-3">
                        <div className="w-full aspect-[3/4] rounded-xl overflow-hidden bg-[#F3EFE6] border border-[#E7DEC8] relative">
                          <Image
                            src={book.cover_image || "/covers/history_cover.png"}
                            fill
                            unoptimized
                            alt={book.name}
                            className="object-cover"
                          />
                        </div>
                        <div>
                          <h3 className="text-sm font-bold text-[#2A2118] line-clamp-2">{book.name}</h3>
                          <p className="text-[11px] text-[#7D6C58] mt-0.5">Recently used subject</p>
                        </div>
                      </div>
                      <div className="space-y-1.5 pt-2 border-t border-[#F3EFE6]">
                        <div className="flex items-center justify-between text-[11px] font-semibold text-[#6E5F4E]">
                          <span>{completed}/{total} done</span>
                          <span>{pct}%</span>
                        </div>
                        <div className="w-full h-1.5 rounded-full bg-[#EFE6D5] overflow-hidden">
                          <div className="h-full rounded-full bg-[#B45309]" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    </Link>
                  );
                })}

                {activeOrRecentTests.map((ass) => (
                  <Link
                    key={ass.assessment_id}
                    href={`/student/assessments/${ass.assessment_id}`}
                    data-testid={`active-test-${ass.assessment_id}`}
                    className="h-full flex flex-col justify-between gap-4 rounded-2xl border border-[#E7DEC8] bg-[#FFFDF9] p-4 hover:border-[#D97706] hover:shadow-md transition-all"
                  >
                    <div className="space-y-2">
                      <div className="w-10 h-10 rounded-xl bg-[#FEF3C7] text-[#B45309] flex items-center justify-center">
                        <FileCheck2 size={18} />
                      </div>
                      <span className="inline-block text-[10px] uppercase font-bold text-[#92400E]">
                        {ass.attempt_status === "in_progress" ? "Active Test" : "Recent Test"}
                      </span>
                      <h3 className="text-sm font-bold text-[#2A2118] line-clamp-2">{ass.title}</h3>
                      <p className="text-xs text-[#7D6C58] capitalize">
                        {ass.subject_id} · {ass.total_marks} marks
                      </p>
                    </div>
                    <span
                      className={`text-center py-2 rounded-xl text-xs font-bold ${
                        ass.attempt_status === "released"
                          ? "bg-[#ECFDF5] text-[#047857]"
                          : ass.attempt_status === "in_progress"
                          ? "bg-[#B45309] text-white"
                          : "bg-[#F3EFE6] text-[#5C4A33]"
                      }`}
                    >
                      {ass.attempt_status === "released"
                        ? `Score ${ass.final_score ?? 0}/${ass.total_marks}`
                        : ass.attempt_status === "in_progress"
                        ? "Resume Test"
                        : "Submitted"}
                    </span>
                  </Link>
                ))}
              </div>
            )}
          </section>

          {/* Recent Chats, Teacher Notes, Announcements — equal ratio cards */}
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 auto-rows-fr">
            <section className="h-full bg-[#FFFDF9] border border-[#E7DEC8] rounded-2xl p-5 flex flex-col gap-3">
              <h2 className="text-sm font-extrabold text-[#2A2118] flex items-center gap-2">
                <MessageSquare className="w-4 h-4 text-[#B45309]" />
                Recent Chats
              </h2>
              {!data || data.recent_conversations.length === 0 ? (
                <p className="text-xs text-[#6E5F4E]">Your saved study chats will appear here.</p>
              ) : (
                <div className="space-y-2 flex-1">
                  {data.recent_conversations.slice(0, 5).map((c) => {
                    const target = c.chapter_id
                      ? `/chat/${c.chapter_id}?resume=1&conversationId=${encodeURIComponent(c.conversation_id)}`
                      : `/chat/subject/${c.subject_id}?resume=1&conversationId=${encodeURIComponent(c.conversation_id)}`;
                    return (
                      <Link
                        key={c.conversation_id}
                        href={target}
                        className="block border border-[#EFE6D5] bg-[#FAF7F0]/60 hover:border-[#D97706] rounded-xl p-3 transition-colors"
                      >
                        <p className="text-xs font-bold text-[#2A2118] truncate">{c.title}</p>
                        <p className="text-[11px] text-[#7D6C58] mt-0.5 capitalize">
                          {c.subject_id} · {c.chapter_id ? "Chapter chat" : "Subject chat"}
                        </p>
                      </Link>
                    );
                  })}
                </div>
              )}
            </section>

            <section id="feedback" className="h-full bg-[#FFFDF9] border border-[#E7DEC8] rounded-2xl p-5 flex flex-col gap-3 scroll-mt-20">
              <h2 className="text-sm font-extrabold text-[#2A2118] flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[#B45309]" />
                Teacher Notes
              </h2>
              {!data || data.teacher_feedback.length === 0 ? (
                <p className="text-xs text-[#6E5F4E]">No teacher notes yet.</p>
              ) : (
                <div className="space-y-2 flex-1">
                  {data.teacher_feedback.slice(0, 5).map((f) => (
                    <div key={f.feedback_id} className="border border-[#EFE6D5] bg-[#FAF7F0]/60 rounded-xl p-3 text-xs space-y-1">
                      <div className="font-bold text-[#2A2118]">{f.faculty_name}</div>
                      <p className="text-[#5C4A33] leading-relaxed">{f.message}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section id="announcements" className="h-full bg-[#FFFDF9] border border-[#E7DEC8] rounded-2xl p-5 flex flex-col gap-3 scroll-mt-20">
              <h2 className="text-sm font-extrabold text-[#2A2118] flex items-center gap-2">
                <Clock className="w-4 h-4 text-[#B45309]" />
                Announcements
              </h2>
              {!data || data.announcements.length === 0 ? (
                <p className="text-xs text-[#6E5F4E]">No classroom announcements right now.</p>
              ) : (
                <div className="space-y-2 flex-1">
                  {data.announcements.slice(0, 5).map((a) => (
                    <div key={a.announcement_id} className="border border-[#EFE6D5] bg-[#FAF7F0]/60 rounded-xl p-3 text-xs space-y-1">
                      <div className="font-bold text-[#2A2118]">
                        {a.title} <span className="font-normal text-[#7D6C58]">({a.classroom_name})</span>
                      </div>
                      <p className="text-[#5C4A33] leading-relaxed">{a.body}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        </main>
      )}
    </div>
  );
}
