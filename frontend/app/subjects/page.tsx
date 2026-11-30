"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { BookOpen, ArrowLeft, ArrowRight, Sparkles, GraduationCap, Compass, Layers } from "lucide-react";
import Navbar from "@/components/Navbar";
import { api } from "@/lib/api";
import type { Subject } from "@/types";

export default function SubjectsDirectoryPage() {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchSubjects() {
      try {
        const data = await api.getSubjects();
        setSubjects(data);
      } catch (err) {
        console.error("Failed to load subjects:", err);
      } finally {
        setLoading(false);
      }
    }
    fetchSubjects();
  }, []);

  const metaMap: Record<string, { icon: string; badge: string; colorClass: string; btnBg: string; tagline: string }> = {
    history: {
      icon: "⚔️",
      badge: "Standard IV · Shivachhatrapati",
      colorClass: "border-amber-200 hover:border-amber-400 bg-amber-50/40",
      btnBg: "bg-amber-600 hover:bg-amber-700",
      tagline: "Explore Hindavi Swaraj, forts, battles, and wise governance with our historical guides.",
    },
    mathematics: {
      icon: "📐",
      badge: "Standard X · Geometry",
      colorClass: "border-blue-200 hover:border-blue-400 bg-blue-50/40",
      btnBg: "bg-blue-600 hover:bg-blue-700",
      tagline: "Master Pythagoras theorem, coordinate geometry, circle tangents & trigonometry with interactive diagrams.",
    },
    environmental_studies: {
      icon: "🏺",
      badge: "Standard V · EVS Part Two",
      colorClass: "border-emerald-200 hover:border-emerald-400 bg-emerald-50/40",
      btnBg: "bg-emerald-600 hover:bg-emerald-700",
      tagline: "Investigate early human origins, stone age evolution, settled farming, and river civilizations.",
    },
    evs: {
      icon: "🏺",
      badge: "Standard V · EVS Part Two",
      colorClass: "border-emerald-200 hover:border-emerald-400 bg-emerald-50/40",
      btnBg: "bg-emerald-600 hover:bg-emerald-700",
      tagline: "Investigate early human origins, stone age evolution, settled farming, and river civilizations.",
    },
    geography: {
      icon: "🌍",
      badge: "Standard X · SSC Geography",
      colorClass: "border-teal-200 hover:border-teal-400 bg-teal-50/40",
      btnBg: "bg-teal-600 hover:bg-teal-700",
      tagline: "Comparative study of India and Brazil: physiography, climate, drainage, natural vegetation & economy.",
    },
    science_1: {
      icon: "⚡",
      badge: "Standard X · SSC Science Part 1",
      colorClass: "border-indigo-200 hover:border-indigo-400 bg-indigo-50/40",
      btnBg: "bg-indigo-600 hover:bg-indigo-700",
      tagline: "Gravitation, periodic classification, chemical reactions, refraction of light, lenses & space missions.",
    },
    science_2: {
      icon: "🧬",
      badge: "Standard X · SSC Science Part 2",
      colorClass: "border-purple-200 hover:border-purple-400 bg-purple-50/40",
      btnBg: "bg-purple-600 hover:bg-purple-700",
      tagline: "Heredity and evolution, life processes, environmental management, animal classification & biotechnology.",
    },
    hindi: {
      icon: "📖",
      badge: "Standard X · लोकभारती (Hindi)",
      colorClass: "border-orange-200 hover:border-orange-400 bg-orange-50/40",
      btnBg: "bg-orange-600 hover:bg-orange-700",
      tagline: "हिंदी गद्य एवं पद्य पाठ, भावार्थ, शब्दार्थ, व्याकरण और उपयोजित लेखन का संपूर्ण अध्ययन।",
    },
    marathi: {
      icon: "📝",
      badge: "Standard X · कुमारभारती (Marathi)",
      colorClass: "border-rose-200 hover:border-rose-400 bg-rose-50/40",
      btnBg: "bg-rose-600 hover:bg-rose-700",
      tagline: "मराठी भाषा आणि साहित्य: पाठ, कवितांचा भावार्थ, शब्दसंपत्ती, व्याकरण घटक व उपयोजित लेखन.",
    },
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      <Navbar />

      <main className="max-w-6xl mx-auto px-4 py-8 flex-1 w-full space-y-8">
        {/* Breadcrumb Header */}
        <div>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors mb-4"
          >
            <ArrowLeft size={14} />
            <span>Back to Dashboard</span>
          </Link>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-blue-100 text-blue-700 mb-2">
                <GraduationCap size={13} />
                <span>Maharashtra State Board Curriculum</span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
                All Subjects Directory
              </h1>
              <p className="text-sm text-slate-600 mt-1 max-w-2xl">
                Select any subject to explore verified textbook chapters, interactive AI personas, visual diagrams, and curriculum mastery.
              </p>
            </div>

            <Link
              href="/subjects/history/story"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold shadow-md transition-all self-start sm:self-auto shrink-0"
            >
              <Compass size={15} />
              <span>Launch History Story Mode</span>
            </Link>
          </div>
        </div>

        {/* Subjects Grid */}
        {loading ? (
          <div className="py-24 text-center text-slate-500">
            <div className="w-10 h-10 border-3 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
            <p className="text-sm font-semibold">Loading authoritative subject catalog...</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {subjects.map((sub) => {
              const meta = metaMap[sub.subject_id] || {
                icon: sub.icon || "📚",
                badge: `Standard ${sub.standard || "X"}`,
                colorClass: "border-slate-200 hover:border-slate-400 bg-white",
                btnBg: "bg-blue-600 hover:bg-blue-700",
                tagline: sub.description || "Comprehensive textbook chapters and interactive tutoring.",
              };

              return (
                <div
                  key={sub.subject_id}
                  className={`rounded-2xl border-2 p-6 transition-all duration-200 flex flex-col justify-between hover:shadow-lg ${meta.colorClass}`}
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-3xl p-2 rounded-xl bg-white shadow-xs border border-slate-200/80">
                        {meta.icon}
                      </span>
                      <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-slate-900/5 text-slate-700 border border-slate-200">
                        {meta.badge}
                      </span>
                    </div>

                    <div>
                      <h2 className="text-lg font-bold text-slate-900">{sub.name}</h2>
                      <p className="text-xs text-slate-600 mt-1 line-clamp-3 leading-relaxed">
                        {meta.tagline}
                      </p>
                    </div>

                    <div className="pt-2 flex items-center gap-3 text-xs text-slate-500 font-medium">
                      <span className="inline-flex items-center gap-1">
                        <Layers size={13} className="text-slate-400" />
                        <strong>{sub.chapters?.length || 0}</strong> Chapters
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <BookOpen size={13} className="text-slate-400" />
                        Textbook Verified
                      </span>
                    </div>
                  </div>

                  <div className="mt-6 pt-4 border-t border-slate-200/80 flex items-center justify-between gap-2">
                    <Link
                      href={`/subjects/${sub.subject_id}`}
                      className={`flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl text-white text-xs font-bold transition-colors shadow-xs ${meta.btnBg}`}
                    >
                      <span>Explore Chapters</span>
                      <ArrowRight size={13} />
                    </Link>

                    {sub.subject_id === "history" && (
                      <Link
                        href="/subjects/history/story"
                        className="px-3 py-2 rounded-xl bg-amber-100 text-amber-800 hover:bg-amber-200 text-xs font-bold transition-colors border border-amber-300 inline-flex items-center gap-1"
                        title="Interactive Story Mode"
                      >
                        <Compass size={13} />
                        <span>Story</span>
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
