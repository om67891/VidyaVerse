"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Lock, ArrowRight } from "lucide-react";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";
import type { Std4QuizLock } from "@/types/contracts";

const CHANNEL_NAME = "vidyaverse_quiz_lock";
const STORAGE_KEY = "vidyaverse_quiz_lock_event";

export function notifyQuizLockChanged(lock: Std4QuizLock) {
  if (typeof window === "undefined") return;
  try {
    if ("BroadcastChannel" in window) {
      const ch = new BroadcastChannel(CHANNEL_NAME);
      ch.postMessage(lock);
      ch.close();
    }
  } catch {}
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ lock, ts: Date.now() }));
  } catch {}
}

export function useQuizChatLock() {
  const { user } = useAuth();
  const [quizLock, setQuizLock] = useState<Std4QuizLock | null>(null);

  useEffect(() => {
    if (!user || user.role !== "student") {
      return;
    }
    let active = true;

    const refresh = async () => {
      try {
        const res = await api.getChatLock();
        if (active) setQuizLock(res.locked ? res : null);
      } catch {}
    };

    void refresh();

    let bc: BroadcastChannel | null = null;
    if ("BroadcastChannel" in window) {
      try {
        bc = new BroadcastChannel(CHANNEL_NAME);
        bc.onmessage = (ev) => {
          const data = ev.data as Std4QuizLock | undefined;
          if (!active || !data) return;
          setQuizLock(data.locked ? data : null);
          void refresh();
        };
      } catch {}
    }

    const onStorage = (ev: StorageEvent) => {
      if (ev.key === STORAGE_KEY) void refresh();
    };
    const onFocus = () => {
      void refresh();
    };

    window.addEventListener("storage", onStorage);
    window.addEventListener("focus", onFocus);
    const timer = window.setInterval(refresh, 15000);

    return () => {
      active = false;
      window.clearInterval(timer);
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("focus", onFocus);
      if (bc) bc.close();
    };
  }, [user]);

  return { quizLock, setQuizLock };
}

export default function QuizLockBanner({
  lock,
  className = "",
}: {
  lock: Std4QuizLock | null | undefined;
  className?: string;
}) {
  if (!lock || !lock.locked) return null;

  return (
    <div
      role="alert"
      data-testid="quiz-chat-lock-banner"
      className={`rounded-2xl border-2 border-amber-400 bg-amber-50 px-4 py-3 flex flex-wrap items-center justify-between gap-3 shadow-xs ${className}`}
    >
      <div className="flex items-center gap-3 min-w-0">
        <div className="w-10 h-10 rounded-xl bg-amber-600 text-white flex items-center justify-center shrink-0">
          <Lock size={18} />
        </div>
        <div className="min-w-0">
          <p className="text-sm font-extrabold text-amber-950">
            {lock.message || "Finish your quiz to use chat again"}
          </p>
          {lock.chapter_title && (
            <p className="text-xs font-medium text-amber-900 truncate">
              Active quiz: {lock.subject_id?.toUpperCase()} — {lock.chapter_title}
            </p>
          )}
        </div>
      </div>

      {lock.resume_url && (
        <Link
          href={lock.resume_url}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-amber-700 hover:bg-amber-800 text-white text-xs font-bold shadow-xs transition-colors shrink-0 min-h-[40px]"
        >
          <span>Resume Quiz</span>
          <ArrowRight size={14} />
        </Link>
      )}
    </div>
  );
}
