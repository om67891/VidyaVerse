"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  GraduationCap,
  ShieldCheck,
  Lock,
  User,
  Eye,
  EyeOff,
  ArrowRight,
  Sparkles,
  UserPlus,
  LogIn,
  Check,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthContext";
import { useToast } from "@/components/ui/ToastContext";
import type { GenderCode } from "@/types/contracts";

function GenderAvatarPicker({
  value,
  onChange,
  label,
  hint,
  required = false,
}: {
  value: GenderCode | null;
  onChange: (g: GenderCode) => void;
  label: string;
  hint?: string;
  required?: boolean;
}) {
  const options: Array<{ code: GenderCode; label: string; src: string }> = [
    { code: "male", label: "Male", src: "/avatars/vidyaverse/male-user.png" },
    { code: "female", label: "Female", src: "/avatars/vidyaverse/female-user.png" },
  ];
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-bold text-[#5C4A33]">
          {label}
          {required && <span className="text-[#B45309] ml-0.5">*</span>}
        </span>
        {hint && <span className="text-[11px] text-[#8B7862]">{hint}</span>}
      </div>
      <div className="grid grid-cols-2 gap-2.5" role="radiogroup" aria-label={label}>
        {options.map((opt) => {
          const selected = value === opt.code;
          return (
            <button
              key={opt.code}
              type="button"
              role="radio"
              aria-checked={selected}
              data-testid={`gender-option-${opt.code}`}
              onClick={() => onChange(opt.code)}
              className={`relative flex items-center gap-2.5 p-2 rounded-2xl border transition-all cursor-pointer text-left ${
                selected
                  ? "bg-[#FEF3C7] border-[#B45309] ring-2 ring-[#B45309]/25 shadow-xs"
                  : "bg-[#FFFDF9] border-[#DDD2BC] hover:border-[#D97706] hover:bg-[#FAF7F0]"
              }`}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={opt.src}
                alt={`${opt.label} avatar`}
                className="w-10 h-10 rounded-full object-cover object-top border border-[#D97706]/50 shrink-0 bg-[#FAF7F0]"
              />
              <span className="text-sm font-bold text-[#2A2118] flex-1">{opt.label}</span>
              {selected && (
                <span className="w-5 h-5 rounded-full bg-[#B45309] text-white flex items-center justify-center shrink-0">
                  <Check size={12} strokeWidth={3} />
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const { login, register, user } = useAuth();
  const toast = useToast();
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [portal, setPortal] = useState<"student" | "faculty">("student");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [gender, setGender] = useState<GenderCode | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [demoMode, setDemoMode] = useState(false);

  useEffect(() => {
    fetch("/api/auth/demo-config", { credentials: "include" })
      .then((r) => (r.ok ? r.json() : { demo_mode: false }))
      .then((d) => {
        setDemoMode(Boolean(d.demo_mode));
        if (typeof window !== "undefined") {
          const params = new URLSearchParams(window.location.search);
          const qp = params.get("portal");
          const m = params.get("mode");
          if (qp === "faculty" || qp === "student") setPortal(qp);
          if (m === "register") {
            setAuthMode("register");
            setPortal("student");
          }
        }
      })
      .catch(() => setDemoMode(false));
  }, []);

  // Automatically navigate signed-in users directly to their dashboard
  useEffect(() => {
    if (!user) return;
    router.replace(user.role === "faculty" || user.role === "admin" ? "/faculty" : "/student/dashboard");
  }, [user, router]);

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

    if (authMode === "register") {
      if (!gender) {
        const msg = "Please select Male or Female to choose your chat avatar.";
        setError(msg);
        toast.warning("Select your gender", msg);
        return;
      }
      if (password.length < 8) {
        const msg = "Password must be at least 8 characters.";
        setError(msg);
        toast.warning("Password too short", msg);
        return;
      }
      setSubmitting(true);
      try {
        const created = await register({
          username: username.trim(),
          display_name: displayName.trim(),
          password,
          gender,
          standard: 4,
        });
        toast.success("Account created!", `Welcome to VidyaVerse, ${created.display_name}.`);
        router.replace("/student/dashboard");
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Unable to register account.";
        setError(msg);
        toast.error("Registration failed", msg);
      } finally {
        setSubmitting(false);
      }
      return;
    }

    setSubmitting(true);
    try {
      const loggedIn = await login(username.trim(), password, portal, gender);
      toast.success("Welcome back!", `Signed in as ${loggedIn.display_name}.`);
      if (loggedIn.role === "faculty" || loggedIn.role === "admin") {
        router.replace("/faculty");
      } else {
        router.replace("/student/dashboard");
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unable to sign in.";
      setError(msg);
      toast.error("Sign-in failed", msg);
    } finally {
      setSubmitting(false);
    }
  };

  if (user) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-b from-[#FAF7F0] to-[#F4EDE0]">
        <div className="w-full max-w-md bg-[#FFFDF9] border border-[#E7DEC8] rounded-3xl p-6 text-center shadow-sm">
          <p className="text-sm font-semibold text-[#5C4A33]">Opening your dashboard...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-b from-[#FAF7F0] via-[#FCF9F2] to-[#F4EDE0]">
      <div className="w-full max-w-md bg-[#FFFDF9] border border-[#E7DEC8] rounded-3xl shadow-[0_14px_32px_rgba(92,64,51,0.1)] p-6 sm:p-8">
        <div className="mb-5 text-center space-y-2">
          <div className="w-12 h-12 rounded-2xl bg-[#B45309] text-white flex items-center justify-center mx-auto shadow-sm">
            <GraduationCap className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-extrabold text-[#2A2118] tracking-tight">
            VidyaVerse
          </h1>
          <p className="text-sm text-[#6E5F4E]">
            {authMode === "login"
              ? "Sign in to go straight to your dashboard"
              : "Create your Standard IV student account"}
          </p>
        </div>

        {/* Sign In / Register switcher */}
        <div
          role="tablist"
          aria-label="Authentication mode"
          className="grid grid-cols-2 gap-2 p-1 bg-[#F3EFE6] rounded-2xl mb-4 border border-[#E7DEC8]"
        >
          <button
            type="button"
            role="tab"
            aria-selected={authMode === "login"}
            data-testid="tab-signin"
            onClick={() => {
              setAuthMode("login");
              setError(null);
            }}
            className={`flex items-center justify-center gap-1.5 py-2 rounded-xl text-sm font-bold transition-all cursor-pointer ${
              authMode === "login"
                ? "bg-[#FFFDF9] text-[#2A2118] shadow-xs"
                : "text-[#6E5F4E] hover:text-[#2A2118]"
            }`}
          >
            <LogIn className="w-4 h-4 text-[#B45309]" />
            Sign In
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={authMode === "register"}
            data-testid="tab-register"
            onClick={() => {
              setAuthMode("register");
              setPortal("student");
              setError(null);
            }}
            className={`flex items-center justify-center gap-1.5 py-2 rounded-xl text-sm font-bold transition-all cursor-pointer ${
              authMode === "register"
                ? "bg-[#FFFDF9] text-[#2A2118] shadow-xs"
                : "text-[#6E5F4E] hover:text-[#2A2118]"
            }`}
          >
            <UserPlus className="w-4 h-4 text-[#B45309]" />
            Register
          </button>
        </div>

        {authMode === "login" && (
          <>
            {/* Dual portal selector */}
            <div
              role="tablist"
              aria-label="Sign-in portal"
              className="grid grid-cols-2 gap-2 p-1 bg-[#FAF7F0] rounded-2xl mb-4 border border-[#E7DEC8]"
            >
              <button
                type="button"
                role="tab"
                aria-selected={portal === "student"}
                onClick={() => {
                  setPortal("student");
                  setError(null);
                }}
                className={`flex items-center justify-center gap-2 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                  portal === "student"
                    ? "bg-[#FFFDF9] text-[#2A2118] shadow-xs border border-[#E7DEC8]"
                    : "text-[#6E5F4E] hover:text-[#2A2118]"
                }`}
              >
                <GraduationCap className="w-3.5 h-3.5 text-[#B45309]" />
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
                className={`flex items-center justify-center gap-2 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                  portal === "faculty"
                    ? "bg-[#FFFDF9] text-[#2A2118] shadow-xs border border-[#E7DEC8]"
                    : "text-[#6E5F4E] hover:text-[#2A2118]"
                }`}
              >
                <ShieldCheck className="w-3.5 h-3.5 text-[#92400E]" />
                Faculty Login
              </button>
            </div>
          </>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {authMode === "register" && (
            <div>
              <label htmlFor="display_name" className="block text-xs font-bold text-[#5C4A33] mb-1.5">
                Full Name
              </label>
              <div className="relative">
                <User className="w-4 h-4 text-[#8B7862] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="display_name"
                  name="display_name"
                  type="text"
                  autoComplete="name"
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="Enter your full name"
                  className="w-full pl-9 pr-3 py-2.5 bg-[#FFFDF9] border border-[#DDD2BC] rounded-xl text-sm text-[#2A2118] placeholder:text-[#9A8A75] focus:outline-none focus:ring-2 focus:ring-[#B45309]/30 focus:border-[#B45309]"
                />
              </div>
            </div>
          )}

          <div>
            <label htmlFor="username" className="block text-xs font-bold text-[#5C4A33] mb-1.5">
              Username
            </label>
            <div className="relative">
              <User className="w-4 h-4 text-[#8B7862] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="username"
                name="username"
                type="text"
                autoComplete="username"
                required
                minLength={authMode === "register" ? 3 : 1}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder={
                  authMode === "register"
                    ? "Choose a username (min 3 characters)"
                    : portal === "student"
                    ? "Enter student username"
                    : "Enter faculty username"
                }
                className="w-full pl-9 pr-3 py-2.5 bg-[#FFFDF9] border border-[#DDD2BC] rounded-xl text-sm text-[#2A2118] placeholder:text-[#9A8A75] focus:outline-none focus:ring-2 focus:ring-[#B45309]/30 focus:border-[#B45309]"
              />
            </div>
          </div>

          <div>
            <label htmlFor="password" className="block text-xs font-bold text-[#5C4A33] mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-[#8B7862] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete={authMode === "register" ? "new-password" : "current-password"}
                required
                minLength={authMode === "register" ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={authMode === "register" ? "Create password (min 8 characters)" : "Enter password"}
                className="w-full pl-9 pr-10 py-2.5 bg-[#FFFDF9] border border-[#DDD2BC] rounded-xl text-sm text-[#2A2118] placeholder:text-[#9A8A75] focus:outline-none focus:ring-2 focus:ring-[#B45309]/30 focus:border-[#B45309]"
              />
              <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-[#8B7862] hover:text-[#2A2118] cursor-pointer"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <GenderAvatarPicker
            value={gender}
            onChange={setGender}
            label="Gender (sets your chat avatar)"
            hint={authMode === "register" ? "Required" : "Optional to update"}
            required={authMode === "register"}
          />

          {error && (
            <div role="alert" className="text-xs text-[#991B1B] bg-[#FEF2F2] border border-[#FECACA] rounded-xl px-3 py-2.5">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 px-4 rounded-xl text-sm font-bold text-white bg-[#B45309] hover:bg-[#92400E] flex items-center justify-center gap-2 transition-colors cursor-pointer disabled:opacity-60 shadow-sm"
          >
            {submitting
              ? authMode === "register"
                ? "Creating account..."
                : "Signing in..."
              : authMode === "register"
              ? "Create Student Account"
              : portal === "student"
              ? "Sign In as Student"
              : "Sign In as Faculty"}
            <ArrowRight className="w-4 h-4" />
          </button>

          {authMode === "login" && demoMode && (
            <button
              type="button"
              onClick={handleUseDemo}
              className="w-full py-2 px-4 rounded-xl text-xs font-semibold border border-[#E7DEC8] bg-[#F3EFE6] hover:bg-[#EAE2D2] text-[#2A2118] flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5 text-[#B45309]" />
              Use Demo Account ({portal === "student" ? "student" : "faculty"})
            </button>
          )}
        </form>
      </div>
    </div>
  );
}
