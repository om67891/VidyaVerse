"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { ArrowLeft, ArrowRight } from "lucide-react";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import type { Subject } from "@/types";

export default function SubjectsDirectoryPage() {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getSubjects()
      .then((data) => setSubjects(data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0] text-[#2A2118] flex flex-col">
      <Navbar />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex-1 w-full space-y-6">
        <div className="space-y-2">
          <Link
            href="/student/dashboard"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#7D6C58] hover:text-[#B45309] transition-colors"
          >
            <ArrowLeft size={14} />
            <span>Back to Dashboard</span>
          </Link>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-[#2A2118]">
            Subjects
          </h1>
          <p className="text-sm text-[#6E5F4E]">
            Choose a subject to explore lessons or ask questions.
          </p>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4 auto-rows-fr">
            {[1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="aspect-[3/4] rounded-2xl bg-[#FFFDF9] border border-[#E7DEC8] animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4 auto-rows-fr">
            {subjects.map((sub) => (
              <Link
                key={sub.subject_id}
                href={`/subjects/${sub.subject_id}`}
                className="h-full rounded-2xl border border-[#E7DEC8] bg-[#FFFDF9] p-3.5 hover:border-[#D97706] hover:shadow-md transition-all flex flex-col justify-between gap-3"
              >
                <div className="space-y-3">
                  <div className="w-full aspect-[3/4] rounded-xl overflow-hidden bg-[#F3EFE6] border border-[#E7DEC8] relative">
                    {sub.cover_image ? (
                      <Image src={sub.cover_image} alt={sub.name} fill unoptimized className="object-cover" />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center text-4xl">{sub.icon}</div>
                    )}
                  </div>
                  <div className="space-y-0.5">
                    <h2 className="text-sm font-bold text-[#2A2118] line-clamp-2">{sub.name}</h2>
                    <p className="text-[11px] text-[#7D6C58]">{sub.chapters?.length || 0} chapters</p>
                  </div>
                </div>
                <span className="inline-flex items-center justify-center gap-1.5 w-full py-2 rounded-xl bg-[#B45309] hover:bg-[#92400E] text-white text-xs font-bold transition-colors">
                  <span>Open</span>
                  <ArrowRight size={13} />
                </span>
              </Link>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
