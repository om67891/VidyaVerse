"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Image from "next/image";
import { ArrowRight, GraduationCap, Shield } from "lucide-react";
import Navbar from "@/components/Navbar";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";
import type { Subject } from "@/types";

export default function HomePage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [loading, setLoading] = useState(true);

  // Send authenticated users directly to their dashboard
  useEffect(() => {
    if (authLoading || !user) return;
    router.replace(user.role === "faculty" || user.role === "admin" ? "/faculty" : "/student/dashboard");
  }, [authLoading, user, router]);

  useEffect(() => {
    let active = true;
    api
      .getSubjects()
      .then((subData) => {
        if (active) setSubjects(subData);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (!authLoading && user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-b from-[#FAF7F0] to-[#F4EDE0]">
        <p className="text-sm font-semibold text-[#5C4A33]">Opening your dashboard...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0] flex flex-col">
      <Navbar />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 w-full space-y-8">
        {/* Warm Welcome Banner */}
        <div className="bg-gradient-to-r from-[#7C2D12] via-[#92400E] to-[#B45309] rounded-3xl p-6 sm:p-10 text-white shadow-lg">
          <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
            <div className="max-w-2xl space-y-3">
              <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight">
                Welcome to VidyaVerse
              </h1>
              <p className="text-base text-amber-50/95 leading-relaxed">
                Explore your textbooks, interactive lessons, chapter chats, and tests in one place.
              </p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 shrink-0 auto-rows-fr">
              <Link
                href="/login?portal=student"
                className="h-full flex items-center gap-3 px-4 py-3.5 rounded-2xl bg-white/15 hover:bg-white/25 border border-white/25 transition-colors"
              >
                <div className="p-2 rounded-xl bg-white/20 text-white shrink-0">
                  <GraduationCap size={20} />
                </div>
                <div>
                  <p className="text-sm font-bold text-white">Student Login</p>
                  <p className="text-[11px] text-amber-100">Go to dashboard</p>
                </div>
              </Link>
              <Link
                href="/login?portal=faculty"
                className="h-full flex items-center gap-3 px-4 py-3.5 rounded-2xl bg-white/15 hover:bg-white/25 border border-white/25 transition-colors"
              >
                <div className="p-2 rounded-xl bg-white/20 text-white shrink-0">
                  <Shield size={20} />
                </div>
                <div>
                  <p className="text-sm font-bold text-white">Faculty Login</p>
                  <p className="text-[11px] text-amber-100">Manage classrooms</p>
                </div>
              </Link>
            </div>
          </div>
        </div>

        {/* Subjects Shelf — uniform card ratios */}
        <section className="space-y-4">
          <h2 className="text-xl font-extrabold text-[#2A2118]">Subjects</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4 auto-rows-fr">
            {loading
              ? [1, 2, 3, 4, 5].map((i) => (
                  <div key={i} className="aspect-[3/4] bg-[#FFFDF9] rounded-2xl border border-[#E7DEC8] animate-pulse" />
                ))
              : subjects.map((sub) => (
                  <Link
                    key={sub.subject_id}
                    href={`/subjects/${sub.subject_id}`}
                    className="h-full flex flex-col justify-between gap-3 rounded-2xl border border-[#E7DEC8] bg-[#FFFDF9] p-3.5 hover:border-[#D97706] hover:shadow-md transition-all"
                  >
                    <div className="space-y-3">
                      <div className="w-full aspect-[3/4] rounded-xl overflow-hidden bg-[#F3EFE6] border border-[#E7DEC8] relative">
                        {sub.cover_image ? (
                          <Image src={sub.cover_image} alt={sub.name} fill unoptimized className="object-cover" />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center text-4xl">{sub.icon}</div>
                        )}
                      </div>
                      <div>
                        <h3 className="text-sm font-bold text-[#2A2118] line-clamp-2">{sub.name}</h3>
                        <p className="text-[11px] text-[#7D6C58] mt-0.5">{sub.chapters?.length || 0} chapters</p>
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs font-bold text-[#B45309] pt-1 border-t border-[#F3EFE6]">
                      Open <ArrowRight size={13} />
                    </span>
                  </Link>
                ))}
          </div>
        </section>
      </main>
    </div>
  );
}
