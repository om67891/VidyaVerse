"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { GraduationCap, LogIn, LogOut, Menu, ShieldCheck, UploadCloud, X } from "lucide-react";
import { api } from "@/lib/api";

import { useAuth } from "@/components/auth/AuthContext";

export default function Navbar() {
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [llmReady, setLlmReady] = useState<boolean | null>(null);
  const [llmProvider, setLlmProvider] = useState<string>("Groq");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { user, logout } = useAuth();

  useEffect(() => {
    async function checkHealth() {
      try {
        const h = await api.health();
        setBackendOk(h.status === "ok");
        setLlmProvider(h.llm_provider || "Groq");
        setLlmReady(h.provider_configured && h.model_available == null ? null : Boolean(h.llm_ready ?? h.model_available));
      } catch {
        setBackendOk(false);
        setLlmReady(false);
      }
    }
    checkHealth();
  }, []);

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-slate-200 shadow-xs">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-2">
        {/* Brand */}
        <Link href="/" className="flex items-center gap-3 group shrink-0">
          <div className="w-10 h-10 rounded-xl bg-blue-600 text-white flex items-center justify-center shadow-sm group-hover:scale-105 transition-transform">
            <GraduationCap size={22} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-lg text-slate-900 tracking-tight">VidyaVerse</span>
              <span className="px-1.5 py-0.5 text-[10px] font-bold uppercase rounded-md bg-blue-50 text-blue-700 border border-blue-200">
                Hub
              </span>
            </div>
            <p className="hidden sm:block text-xs text-slate-500 font-medium">Textbook-Grounded Interactive Learning</p>
          </div>
        </Link>

        {/* Navigation */}
        <nav aria-label="Main navigation" className="hidden md:flex items-center gap-1 sm:gap-2">
          <Link
            href="/"
            className="px-3 py-1.5 rounded-lg text-sm font-semibold text-slate-700 hover:text-blue-600 hover:bg-slate-100 transition-colors"
          >
            Home
          </Link>
          <Link
            href="/subjects"
            className="px-3 py-1.5 rounded-lg text-sm font-semibold text-slate-700 hover:text-blue-600 hover:bg-slate-100 transition-colors"
          >
            Subjects
          </Link>
          {user?.role === "student" && (
            <Link
              href="/student/dashboard"
              className="px-3 py-1.5 rounded-lg text-sm font-semibold text-amber-800 bg-amber-50 hover:bg-amber-100 border border-amber-200/80 transition-colors"
            >
              My Dashboard
            </Link>
          )}
          {(user?.role === "faculty" || user?.role === "admin") && (
            <Link
              href="/faculty"
              className="px-3 py-1.5 rounded-lg text-sm font-semibold text-indigo-700 bg-indigo-50/80 hover:bg-indigo-100 border border-indigo-200/80 transition-colors flex items-center gap-1.5 ml-1"
            >
              <UploadCloud size={15} />
              Faculty Workspace
            </Link>
          )}
        </nav>

        {/* Auth & Admin Provider Switcher & Status Pill */}
        <div className="flex items-center gap-2 shrink-0">
          
          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-100 text-xs font-semibold text-slate-700 border border-slate-200">
                {user.role !== "student" && <ShieldCheck size={13} className="text-indigo-600" />}
                {user.display_name}
              </span>
              <button
                type="button"
                onClick={() => logout()}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-slate-700 border border-slate-200 hover:bg-slate-100 transition-colors cursor-pointer"
              >
                <LogOut size={13} />
                Sign Out
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-900 text-white hover:bg-slate-800 transition-colors"
            >
              <LogIn size={13} />
              Sign In
            </Link>
          )}
          <button
            type="button"
            aria-label="Toggle mobile navigation"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="md:hidden p-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 cursor-pointer"
          >
            {mobileMenuOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
          <div
            title={
              backendOk === false
                ? "Backend API server is unreachable"
                : llmReady === true
                ? `Backend online & ${llmProvider.toUpperCase()} LLM configured`
                : `Backend online, but ${llmProvider.toUpperCase()} has not completed a successful request`
            }
            className={`hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
              backendOk === false
                ? "bg-rose-50 text-rose-700 border-rose-200"
                : backendOk === true && llmReady === true
                ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                : backendOk === true
                ? "bg-amber-50 text-amber-800 border-amber-300"
                : "bg-slate-100 text-slate-600 border-slate-200"
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                backendOk === false
                  ? "bg-rose-500"
                  : backendOk === true && llmReady === true
                  ? "bg-emerald-500 animate-pulse"
                  : backendOk === true
                  ? "bg-amber-500"
                  : "bg-slate-400"
              }`}
            />
            <span>
              {backendOk === false
                ? "Offline"
                : backendOk === true && llmReady === true
                ? "Groq ready"
                : backendOk === true
                ? llmReady === null ? "Groq configured" : "Groq unavailable"
                : "..."}
            </span>
          </div>
        </div>
      </div>
      {mobileMenuOpen && (
        <nav aria-label="Mobile navigation" className="md:hidden border-t border-slate-200 bg-white px-4 py-3 flex flex-col gap-2 text-sm font-semibold">
          <Link href="/" onClick={() => setMobileMenuOpen(false)} className="py-1.5 text-slate-800">Home</Link>
          <Link href="/subjects" onClick={() => setMobileMenuOpen(false)} className="py-1.5 text-slate-800">Subjects</Link>
          {user?.role === "student" && (
            <Link href="/student/dashboard" onClick={() => setMobileMenuOpen(false)} className="py-1.5 text-amber-800">My Dashboard</Link>
          )}
          {(user?.role === "faculty" || user?.role === "admin") && (
            <Link href="/faculty" onClick={() => setMobileMenuOpen(false)} className="py-1.5 text-indigo-700">Faculty Workspace</Link>
          )}
        </nav>
      )}
    </header>
  );
}
