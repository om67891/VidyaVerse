"use client";

import { useEffect, useState, Suspense } from "react";
import Link from "next/link";
import Image from "next/image";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  BookOpen,
  ChevronRight,
  Layers,
  Loader2,
  MessageCircle,
} from "lucide-react";
import Navbar from "@/components/Navbar";
import QuizLockBanner, { useQuizChatLock } from "@/components/QuizLockBanner";
import { useAuth } from "@/components/auth/AuthContext";
import { useToast } from "@/components/ui/ToastContext";
import { api } from "@/lib/api";
import type { Subject, Chapter } from "@/types";

function getGeneralPersonaFallback(sid: string): string {
  const k = sid.toLowerCase();
  if (k === "history") return "jijamata";
  if (k === "mathematics") return "maths_guide";
  if (k === "marathi") return "marathi_tutor";
  if (k === "evs1" || k === "evs") return "evs1_guide";
  return "english_tutor";
}

function SubjectDashboardContent() {
  const params = useParams();
  const router = useRouter();
  const rawSubjectId = (params.subjectId as string) || "history";
  const subjectId =
    rawSubjectId.toLowerCase() === "evs" || rawSubjectId.toLowerCase() === "environmental_studies"
      ? "evs1"
      : rawSubjectId;

  const { user } = useAuth();
  const { quizLock } = useQuizChatLock();
  const toast = useToast();

  const [filter, setFilter] = useState("");
  const [subject, setSubject] = useState<Subject | null>(null);
  const [sharedPersonaId, setSharedPersonaId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);

  useEffect(() => {
    async function loadSubject() {
      setLoading(true);
      setError(null);
      try {
        const data = await api.getSubject(subjectId);
        setSubject(data);
        if (user) {
          try {
            const p = await api.getCanonicalSubjectPersona(data.subject_id);
            setSharedPersonaId(p.persona_id);
          } catch {
            setSharedPersonaId(getGeneralPersonaFallback(data.subject_id));
          }
        } else {
          setSharedPersonaId(getGeneralPersonaFallback(data.subject_id));
        }
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to load subject");
      } finally {
        setLoading(false);
      }
    }
    void loadSubject();
  }, [subjectId, user]);

  // Global subject-wide chat — ALWAYS opens a fresh new chat window with the default general persona
  const handleAskAnyQuestion = () => {
    if (!subject || quizLock?.locked) return;
    if (!user) {
      router.push("/login");
      return;
    }
    const persona = sharedPersonaId || getGeneralPersonaFallback(subject.subject_id);
    router.push(`/chat/subject/${subject.subject_id}?persona=${encodeURIComponent(persona)}`);
  };

  // Chapter-wise chat — prepares chapter data silently behind the scenes, then opens a fresh chat window
  const handleAskAboutChapter = async (chapter: Chapter) => {
    if (!subject || quizLock?.locked) return;
    if (!user) {
      router.push("/login");
      return;
    }
    setActionBusyId(chapter.chapter_id);
    try {
      const status = await api.preloadChapterEmbeddings(chapter.chapter_id, {
        subject_id: subject.subject_id,
        board_id: user.board_id || "maharashtra_ssc",
        standard: subject.standard,
        generate_if_missing: true,
      });
      const persona =
        status.canonical_persona_id ||
        sharedPersonaId ||
        getGeneralPersonaFallback(subject.subject_id);
      router.push(
        `/chat/${encodeURIComponent(chapter.chapter_id)}?persona=${encodeURIComponent(
          persona
        )}&subject=${encodeURIComponent(subject.subject_id)}`
      );
    } catch (err) {
      toast.error(
        "Unable to open chapter chat",
        err instanceof Error ? err.message : "Please try again in a moment."
      );
    } finally {
      setActionBusyId(null);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] to-[#F4EDE0] flex flex-col">
        <Navbar />
        <div className="flex-1 flex items-center justify-center p-8">
          <div className="text-center space-y-3">
            <div className="w-10 h-10 border-4 border-[#B45309] border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-sm font-semibold text-[#6E5F4E]">Loading subject...</p>
          </div>
        </div>
      </div>
    );
  }

  if (error || !subject) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] to-[#F4EDE0] flex flex-col">
        <Navbar />
        <div className="flex-1 max-w-xl mx-auto px-4 py-16 text-center space-y-4">
          <h2 className="text-xl font-bold text-[#2A2118]">Subject Not Found</h2>
          <p className="text-sm text-[#6E5F4E]">{error || "The requested subject is not configured."}</p>
          <Link
            href="/student/dashboard"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#B45309] text-white font-bold text-sm hover:bg-[#92400E]"
          >
            <ArrowLeft size={16} /> Back to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  const filteredChapters = subject.chapters.filter((ch) =>
    (ch.chapter_number + " " + ch.title).toLowerCase().includes(filter.trim().toLowerCase())
  );

  return (
    <div className="min-h-screen bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0] flex flex-col">
      <Navbar />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 w-full flex flex-col">
        {/* Breadcrumb */}
        <div className="flex items-center gap-2 text-xs font-semibold text-[#7D6C58] mb-5">
          <Link href="/student/dashboard" className="hover:text-[#B45309] flex items-center gap-1 transition-colors">
            <ArrowLeft size={14} /> Dashboard
          </Link>
          <span>/</span>
          <span className="text-[#2A2118] font-bold">{subject.name}</span>
        </div>

        <QuizLockBanner lock={quizLock} className="mb-5" />

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start flex-1">
          {/* LEFT PANEL: Book cover image + ONLY ONE global chat button below it */}
          <div className="lg:col-span-4 rounded-3xl p-6 bg-[#FFFDF9] border border-[#E7DEC8] shadow-[0_8px_24px_rgba(92,64,51,0.07)] space-y-6 lg:sticky lg:top-20 flex flex-col items-center">
            <div className="w-full max-w-[260px] aspect-[3/4] rounded-2xl overflow-hidden shadow-lg border-4 border-white bg-[#F3EFE6] relative">
              {subject.cover_image ? (
                <Image
                  src={subject.cover_image}
                  alt={`${subject.name} Textbook Cover`}
                  fill
                  unoptimized
                  className="object-cover"
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-5xl">
                  {subject.icon}
                </div>
              )}
            </div>

            <button
              type="button"
              disabled={Boolean(quizLock?.locked)}
              onClick={handleAskAnyQuestion}
              data-testid="ask-any-question-btn"
              className="w-full max-w-[260px] py-3.5 px-5 rounded-xl bg-[#B45309] hover:bg-[#92400E] text-white font-bold text-sm shadow-sm flex items-center justify-center gap-2 transition-colors cursor-pointer disabled:opacity-50"
            >
              <MessageCircle size={18} />
              <span>Ask any question</span>
            </button>
          </div>

          {/* RIGHT PANEL: Chapter Explorer */}
          <div className="lg:col-span-8 flex flex-col space-y-4">
            <div className="pb-3 border-b border-[#E7DEC8]">
              <h1 className="text-2xl font-extrabold text-[#2A2118] tracking-tight flex items-center gap-2">
                <Layers size={20} className="text-[#B45309]" />
                <span>{subject.name}</span>
              </h1>
              <p className="text-xs text-[#7D6C58] mt-0.5">
                {subject.chapters.length} chapters
              </p>
            </div>

            <input
              type="search"
              aria-label="Search chapters"
              placeholder="Search by chapter name or number"
              className="rounded-xl px-4 py-2.5 bg-[#FFFDF9] border border-[#DDD2BC] text-sm text-[#2A2118] placeholder:text-[#9A8A75] focus:outline-none focus:ring-2 focus:ring-[#B45309]/30 focus:border-[#B45309]"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />

            <div className="flex flex-col gap-3 lg:max-h-[calc(100vh-220px)] lg:overflow-y-auto pr-1">
              {filteredChapters.map((ch) => {
                const chapterOverviewUrl = `/subjects/${subjectId}/chapters/${ch.chapter_id}`;
                return (
                  <div
                    key={ch.chapter_id}
                    className="shrink-0 min-h-[76px] p-4 rounded-2xl bg-[#FFFDF9] border border-[#E7DEC8] hover:border-[#D97706] shadow-2xs transition-all flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-3.5 flex-1 min-w-0">
                      <div className="w-10 h-10 rounded-xl bg-[#FEF3C7] text-[#92400E] font-extrabold text-sm flex items-center justify-center shrink-0">
                        {String(ch.chapter_number).padStart(2, "0")}
                      </div>

                      <div className="flex-1 min-w-0 space-y-0.5">
                        <Link
                          href={chapterOverviewUrl}
                          className="inline-flex items-center gap-1.5 text-sm font-bold text-[#2A2118] hover:text-[#B45309] transition-colors leading-snug max-w-full"
                        >
                          <BookOpen size={14} className="text-[#8B7862] shrink-0" />
                          <span className="truncate">{ch.title}</span>
                          <ChevronRight size={14} className="text-[#8B7862] shrink-0" />
                        </Link>
                        {ch.printed_book_page_start && (
                          <p className="text-[11px] text-[#7D6C58] font-medium">
                            Pages {ch.printed_book_page_start}–{ch.printed_book_page_end}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
                      <Link
                        href={chapterOverviewUrl}
                        className="px-3.5 py-2 rounded-xl text-xs font-semibold text-[#5C4A33] bg-[#F3EFE6] hover:bg-[#EAE2D2] transition-colors min-h-[38px] inline-flex items-center"
                      >
                        Lesson
                      </Link>
                      <button
                        type="button"
                        disabled={Boolean(quizLock?.locked) || actionBusyId === ch.chapter_id}
                        data-testid={`ask-chapter-btn-${ch.chapter_id}`}
                        onClick={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                          void handleAskAboutChapter(ch);
                        }}
                        className="px-3.5 py-2 rounded-xl text-xs font-bold bg-[#B45309] hover:bg-[#92400E] text-white shadow-2xs flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50 min-h-[38px]"
                      >
                        {actionBusyId === ch.chapter_id ? (
                          <>
                            <Loader2 size={14} className="animate-spin" />
                            <span>Opening...</span>
                          </>
                        ) : (
                          <>
                            <MessageCircle size={14} />
                            <span>Ask question about this chapter</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

export default function SubjectDashboard() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-[#6E5F4E]">Loading subject...</div>}>
      <SubjectDashboardContent />
    </Suspense>
  );
}
