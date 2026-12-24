"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { FileCheck2 } from "lucide-react";
import Navbar from "@/components/Navbar";
import QuizLockBanner, { useQuizChatLock } from "@/components/QuizLockBanner";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";

interface AssignedAssessment {
  assessment_id: string;
  title: string;
  kind: string;
  subject_id: string;
  total_marks: number;
  duration_minutes: number;
  due_at?: string | null;
  attempt_status?: string | null;
  final_score?: number | null;
}

export default function StudentTestsPage() {
  const { user, loading: authLoading } = useAuth();
  const { quizLock } = useQuizChatLock();
  const [items, setItems] = useState<AssignedAssessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<"all" | "pending" | "completed">("all");

  useEffect(() => {
    if (!user) return;
    let active = true;
    api
      .request<{ assigned_assessments?: AssignedAssessment[] }>("/api/student/dashboard")
      .then((res) => {
        if (active) setItems(res.assigned_assessments || []);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [user]);

  const filtered = items.filter((a) => {
    if (tab === "pending") return !a.attempt_status || a.attempt_status === "in_progress";
    if (tab === "completed") return Boolean(a.attempt_status && a.attempt_status !== "in_progress");
    return true;
  });

  return (
    <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0] flex flex-col">
      <Navbar />

      <main className="flex-1 w-full max-w-6xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6">
        <QuizLockBanner lock={quizLock} />

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-[#2A2118] flex items-center gap-2">
              <FileCheck2 className="w-6 h-6 text-[#B45309]" />
              <span>Tests & Work</span>
            </h1>
            <p className="text-sm text-[#6E5F4E] mt-0.5">
              All classroom tests and practice work assigned by your teachers
            </p>
          </div>

          <div className="inline-flex p-1 rounded-xl bg-[#EFE6D5] border border-[#E7DEC8] text-xs font-bold">
            {(
              [
                ["all", "All"],
                ["pending", "Pending"],
                ["completed", "Completed"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`px-3.5 py-1.5 rounded-lg transition-colors cursor-pointer ${
                  tab === key ? "bg-[#FFFDF9] text-[#2A2118] shadow-2xs" : "text-[#6E5F4E] hover:text-[#2A2118]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {!authLoading && !user ? (
          <div className="bg-[#FFFDF9] border border-[#E7DEC8] rounded-3xl p-8 text-center">
            <Link href="/login" className="px-5 py-2.5 rounded-xl bg-[#B45309] text-white text-sm font-bold">
              Sign In
            </Link>
          </div>
        ) : loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 auto-rows-fr">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-44 rounded-2xl bg-[#FFFDF9] border border-[#E7DEC8] animate-pulse" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <div className="bg-[#FFFDF9] border border-[#E7DEC8] rounded-2xl p-8 text-center text-sm text-[#6E5F4E]">
            No {tab === "all" ? "" : `${tab} `}tests or work found.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 auto-rows-fr" data-testid="tests-work-grid">
            {filtered.map((ass) => (
              <div
                key={ass.assessment_id}
                className="h-full bg-[#FFFDF9] border border-[#E7DEC8] rounded-2xl p-5 flex flex-col justify-between gap-4 shadow-2xs hover:border-[#D97706] transition-colors"
              >
                <div className="space-y-1.5">
                  <span className="inline-block text-[10px] uppercase font-bold px-2.5 py-0.5 rounded-full bg-[#FEF3C7] text-[#92400E]">
                    {ass.subject_id} · {ass.kind.replace("_", " ")}
                  </span>
                  <h2 className="font-bold text-[#2A2118] text-sm line-clamp-2">{ass.title}</h2>
                  <p className="text-xs text-[#7D6C58]">
                    {ass.total_marks} marks · {ass.duration_minutes} mins
                    {ass.due_at ? ` · Due ${ass.due_at.slice(0, 10)}` : ""}
                  </p>
                </div>

                {ass.attempt_status === "released" ? (
                  <div className="flex items-center justify-between pt-3 border-t border-[#F3EFE6]">
                    <span className="text-xs font-bold text-[#047857]">
                      Score: {ass.final_score ?? 0}/{ass.total_marks}
                    </span>
                    <Link
                      href={`/student/assessments/${ass.assessment_id}`}
                      className="text-xs font-bold text-[#B45309] hover:underline"
                    >
                      View Report
                    </Link>
                  </div>
                ) : (
                  <Link
                    href={`/student/assessments/${ass.assessment_id}`}
                    className="text-center py-2.5 rounded-xl bg-[#B45309] hover:bg-[#92400E] text-white text-xs font-bold transition-colors"
                  >
                    {ass.attempt_status === "in_progress"
                      ? "Resume Test"
                      : ass.attempt_status
                      ? "Submitted"
                      : "Start Test"}
                  </Link>
                )}
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
