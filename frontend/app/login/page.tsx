"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { GraduationCap, ShieldCheck, Lock, User, Eye, EyeOff, ArrowRight, Sparkles } from "lucide-react";
import { useAuth } from "@/components/auth/AuthContext";

export default function LoginPage() {
  const router = useRouter();
  const { login, user, logout } = useAuth();
  const [portal, setPortal] = useState<"student" | "faculty">("student");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [demoMode, setDemoMode] = useState(false);

  useEffect(() => {
    fetch("/api/auth/demo-config", { credentials: "include" })
      .then((r) => (r.ok ? r.json() : { demo_mode: false }))
      .then((d) => {
        setDemoMode(Boolean(d.demo_mode));
        const qp = typeof window !== "undefined" ? new URLSearchParams(window.location.search).get("portal") : null;
        if (qp === "faculty" || qp === "student") setPortal(qp);
      })
      .catch(() => setDemoMode(false));
  }, []);

  const handleUseDemo = () => {
    setError(null);
    if (portal === "student") {
      setUsername("student");
      setPassword("Student@123");
    } else {
      setUsername("faculty");
      setPassword("Faculty@123");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const loggedIn = await login(username.trim(), password, portal);
      if (loggedIn.role === "faculty" || loggedIn.role === "admin") {
        router.push("/faculty");
      } else {
        router.push("/student/dashboard");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  if (user) {
    return (
      <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center p-4 bg-slate-50">
        <div className="w-full max-w-md bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl bg-amber-100 text-amber-800 flex items-center justify-center font-bold text-lg">
              {user.display_name.slice(0, 1)}
            </div>
            <div>
              <h1 className="font-bold text-slate-900">{user.display_name}</h1>
              <p className="text-xs text-slate-500 capitalize">
                Signed in as {user.role} {user.standard ? `• Standard ${user.standard}` : ""}
              </p>
            </div>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => router.push(user.role === "student" ? "/student/dashboard" : "/faculty")}
              className="flex-1 bg-slate-900 text-white rounded-xl py-2.5 px-4 text-sm font-semibold hover:bg-slate-800 transition-colors cursor-pointer"
            >
              Continue to Dashboard
            </button>
            <button
              onClick={() => logout()}
              className="border border-slate-300 text-slate-700 rounded-xl py-2.5 px-4 text-sm font-medium hover:bg-slate-50 transition-colors cursor-pointer"
            >
              Sign Out
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center p-4 bg-gradient-to-b from-amber-50/40 via-white to-slate-50">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-2xl shadow-lg p-6 sm:p-8">
        <div className="mb-5 text-center">
          <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">
            VidyaVerse Learning Hub
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Choose your portal to start learning or managing classrooms
          </p>
        </div>

        {/* Dual visible portal selector */}
        <div
          role="tablist"
          aria-label="Sign-in portal"
          className="grid grid-cols-2 gap-2 p-1 bg-slate-100 rounded-xl mb-4"
        >
          <button
            type="button"
            role="tab"
            aria-selected={portal === "student"}
            onClick={() => {
              setPortal("student");
              setError(null);
            }}
            className={`flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-semibold transition-all cursor-pointer ${
              portal === "student"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <GraduationCap className="w-4 h-4 text-amber-600" />
            Student Login
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={portal === "faculty"}
            onClick={() => {
              setPortal("faculty");
              setError(null);
            }}
            className={`flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-semibold transition-all cursor-pointer ${
              portal === "faculty"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <ShieldCheck className="w-4 h-4 text-indigo-600" />
            Faculty Login
          </button>
        </div>

        {/* Portal purpose description */}
        <div className="mb-5 rounded-xl px-3.5 py-2.5 text-xs border bg-slate-50 border-slate-200 text-slate-700">
          {portal === "student" ? (
            <span>
              <strong>Student Portal:</strong> Access 8 textbook subjects, historical & math AI personas, interactive diagrams, flashcards, and timed tests.
            </span>
          ) : (
            <span>
              <strong>Faculty Portal:</strong> Manage classrooms, syllabus plans, PDF uploads, question banks, assessments, student marking, and analytics.
            </span>
          )}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="username" className="block text-xs font-semibold text-slate-700 mb-1.5">
              Username
            </label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="username"
                name="username"
                type="text"
                autoComplete="username"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder={portal === "student" ? "Enter student username" : "Enter faculty username"}
                className="w-full pl-9 pr-3 py-2.5 border border-slate-300 rounded-xl text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-amber-500/40 focus:border-amber-500"
              />
            </div>
          </div>

          <div>
            <label htmlFor="password" className="block text-xs font-semibold text-slate-700 mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="w-full pl-9 pr-10 py-2.5 border border-slate-300 rounded-xl text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-amber-500/40 focus:border-amber-500"
              />
              <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          {error && (
            <div role="alert" className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2.5">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className={`w-full py-2.5 px-4 rounded-xl text-sm font-semibold text-white flex items-center justify-center gap-2 transition-colors cursor-pointer disabled:opacity-60 ${
              portal === "student"
                ? "bg-amber-600 hover:bg-amber-700"
                : "bg-indigo-600 hover:bg-indigo-700"
            }`}
          >
            {submitting ? "Signing in..." : portal === "student" ? "Sign In as Student" : "Sign In as Faculty"}
            <ArrowRight className="w-4 h-4" />
          </button>

          {demoMode && (
            <button
              type="button"
              onClick={handleUseDemo}
              className="w-full py-2 px-4 rounded-xl text-xs font-semibold border border-slate-300 bg-slate-50 hover:bg-slate-100 text-slate-800 flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-600" />
              Use Demo Account ({portal === "student" ? "student" : "faculty"})
            </button>
          )}
        </form>
      </div>
    </div>
  );
}
