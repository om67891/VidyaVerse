"use client";

import Link from "next/link";
import { GraduationCap, LogIn, LogOut, Menu, ShieldCheck } from "lucide-react";
import NotificationBell from "@/components/NotificationBell";
import { useGlobalSidebar } from "@/components/GlobalSidebar";
import { useAuth, getUserAvatarUrl } from "@/components/auth/AuthContext";

export default function Navbar() {
  const { user, logout } = useAuth();
  const { toggleMobile } = useGlobalSidebar();

  const homeHref = user
    ? user.role === "student"
      ? "/student/dashboard"
      : "/faculty"
    : "/";

  return (
    <header className="sticky top-0 z-30 bg-[#FFFDF9]/95 backdrop-blur-md border-b border-[#E7DEC8] shadow-[0_2px_10px_rgba(92,64,51,0.05)]">
      <div className="w-full px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
        {/* Left: Mobile menu toggle + Brand (hidden on lg when sidebar already shows brand) */}
        <div className="flex items-center gap-2.5 min-w-0">
          {user && (
            <button
              type="button"
              aria-label="Open navigation sidebar"
              onClick={toggleMobile}
              className="lg:hidden p-2 rounded-xl border border-[#E7DEC8] bg-[#FFFDF9] text-[#2A2118] hover:bg-[#F3EFE6] cursor-pointer"
            >
              <Menu size={18} />
            </button>
          )}
          <Link href={homeHref} className={`flex items-center gap-2.5 group shrink-0 ${user ? "lg:hidden" : ""}`}>
            <div className="w-9 h-9 rounded-xl bg-[#B45309] text-white flex items-center justify-center shadow-sm">
              <GraduationCap size={20} />
            </div>
            <span className="font-extrabold text-lg text-[#2A2118] tracking-tight">
              VidyaVerse
            </span>
          </Link>
        </div>

        {/* Right: Notification Bell & Auth Controls */}
        <div className="flex items-center gap-2 shrink-0">
          <NotificationBell />
          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden sm:inline-flex items-center gap-2 pl-1.5 pr-3 py-1 rounded-xl bg-[#F3EFE6] text-xs font-semibold text-[#2A2118] border border-[#E7DEC8]">
                {user.role === "student" || user.gender ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={getUserAvatarUrl(user.gender)}
                    alt={`${user.display_name} avatar`}
                    className="w-6 h-6 rounded-full object-cover object-top border border-[#D97706] bg-[#FFFDF9]"
                  />
                ) : (
                  <ShieldCheck size={14} className="text-[#B45309] ml-1" />
                )}
                {user.display_name}
              </span>
              <button
                type="button"
                onClick={() => logout()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-[#5C4A33] border border-[#E7DEC8] bg-[#FFFDF9] hover:bg-[#F3EFE6] transition-colors cursor-pointer"
              >
                <LogOut size={13} />
                <span className="hidden sm:inline">Sign Out</span>
              </button>
            </div>
          ) : (
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-[#B45309] hover:bg-[#92400E] text-white transition-colors shadow-xs"
            >
              <LogIn size={13} />
              Sign In
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
