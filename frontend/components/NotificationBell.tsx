"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { Bell, CheckCheck, FileCheck2, Megaphone, AlertTriangle, MessageSquare } from "lucide-react";
import { useAuth } from "@/components/auth/AuthContext";
import { useToast } from "@/components/ui/ToastContext";
import { api } from "@/lib/api";

export interface AppNotificationItem {
  id: string;
  kind: "assessment" | "announcement" | "feedback" | "warning";
  title: string;
  body: string;
  href?: string;
  createdAt?: string;
}

interface StudentDashboardNotifSlice {
  assigned_assessments?: Array<{
    assessment_id: string;
    title: string;
    subject_id: string;
    attempt_status?: string | null;
    due_at?: string | null;
  }>;
  announcements?: Array<{
    announcement_id: string;
    classroom_name: string;
    title: string;
    body: string;
    created_at?: string;
  }>;
  teacher_feedback?: Array<{
    feedback_id: string;
    faculty_name: string;
    message: string;
    created_at?: string;
  }>;
}

function readSeenSet(key: string): Set<string> {
  if (typeof window === "undefined") return new Set();
  try {
    const raw = localStorage.getItem(key);
    const parsed = raw ? JSON.parse(raw) : [];
    return new Set(Array.isArray(parsed) ? parsed.map(String) : []);
  } catch {
    return new Set();
  }
}

function writeSeenSet(key: string, ids: Set<string>) {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(key, JSON.stringify(Array.from(ids).slice(-120)));
  } catch {}
}

export default function NotificationBell() {
  const { user } = useAuth();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<AppNotificationItem[]>([]);
  const [seenIds, setSeenIds] = useState<Set<string>>(new Set());
  const toastedRef = useRef<Set<string>>(new Set());
  const panelRef = useRef<HTMLDivElement>(null);

  const storageKey = user ? `vv_seen_notifs_${user.user_id}` : "";

  useEffect(() => {
    if (!user) return;
    let active = true;

    const load = async () => {
      const next: AppNotificationItem[] = [];
      if (user.role === "student") {
        try {
          const [dash, lock] = await Promise.all([
            api.request<StudentDashboardNotifSlice>("/api/student/dashboard"),
            api.getChatLock().catch(() => ({ locked: false as const })),
          ]);

          if (lock && "locked" in lock && lock.locked) {
            next.push({
              id: `lock_${lock.chapter_id || "active"}`,
              kind: "warning",
              title: "Quiz in progress",
              body: lock.message || "Finish your active quiz to use chat again.",
              href: lock.resume_url || "/student/dashboard",
            });
          }

          for (const a of dash.assigned_assessments || []) {
            if (!a.attempt_status || a.attempt_status === "in_progress") {
              next.push({
                id: `ass_${a.assessment_id}_${a.attempt_status || "new"}`,
                kind: "assessment",
                title: a.attempt_status === "in_progress" ? `Resume test: ${a.title}` : `New test assigned: ${a.title}`,
                body: `Subject: ${a.subject_id}${a.due_at ? ` · Due ${a.due_at.slice(0, 10)}` : ""}`,
                href: `/student/assessments/${a.assessment_id}`,
              });
            }
          }

          for (const ann of dash.announcements || []) {
            next.push({
              id: `ann_${ann.announcement_id}`,
              kind: "announcement",
              title: ann.title,
              body: `${ann.classroom_name}: ${ann.body}`,
              href: "/student/dashboard#announcements",
              createdAt: ann.created_at,
            });
          }

          for (const fb of dash.teacher_feedback || []) {
            next.push({
              id: `fb_${fb.feedback_id}`,
              kind: "feedback",
              title: `Note from ${fb.faculty_name}`,
              body: fb.message,
              href: "/student/dashboard#feedback",
              createdAt: fb.created_at,
            });
          }
        } catch {}
      } else {
        try {
          const vids = await api.getFacultyStd4Videos(undefined, true);
          if ((vids.total || 0) > 0) {
            next.push({
              id: `fac_vid_pending_${vids.total}`,
              kind: "warning",
              title: `${vids.total} chapter video(s) pending review`,
              body: "Review chapter videos in the Faculty Workspace.",
              href: "/faculty",
            });
          }
        } catch {}
      }

      if (!active) return;
      const savedSeen = readSeenSet(storageKey);
      setSeenIds(savedSeen);
      setItems(next);

      // Fire one subtle toast per unread item per session (never re-spamming across route changes)
      const toastedKey = `vv_toasted_notifs_${user.user_id}`;
      let sessionToasted: Set<string>;
      try {
        const raw = sessionStorage.getItem(toastedKey);
        sessionToasted = new Set(raw ? JSON.parse(raw) : []);
      } catch {
        sessionToasted = new Set();
      }
      let newToastCount = 0;
      for (const it of next) {
        if (!savedSeen.has(it.id) && !toastedRef.current.has(it.id) && !sessionToasted.has(it.id)) {
          toastedRef.current.add(it.id);
          sessionToasted.add(it.id);
          if (it.kind === "warning") {
            toast.warning(it.title, it.body);
            newToastCount += 1;
          } else if (newToastCount < 2) {
            toast.info(it.title, it.body);
            newToastCount += 1;
          }
        }
      }
      try {
        sessionStorage.setItem(toastedKey, JSON.stringify(Array.from(sessionToasted).slice(-120)));
      } catch {}
    };

    void load();
    const timer = window.setInterval(load, 60000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [user, storageKey, toast]);

  useEffect(() => {
    const onOutside = (e: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

  const unreadCount = useMemo(
    () => items.filter((it) => !seenIds.has(it.id)).length,
    [items, seenIds]
  );

  if (!user) return null;

  const markAllRead = () => {
    const all = new Set(seenIds);
    for (const it of items) all.add(it.id);
    setSeenIds(all);
    writeSeenSet(storageKey, all);
  };

  const markOneRead = (id: string) => {
    const next = new Set(seenIds);
    next.add(id);
    setSeenIds(next);
    writeSeenSet(storageKey, next);
    setOpen(false);
  };

  const renderIcon = (kind: AppNotificationItem["kind"]) => {
    if (kind === "assessment") return <FileCheck2 size={15} className="text-[#B45309]" />;
    if (kind === "announcement") return <Megaphone size={15} className="text-[#047857]" />;
    if (kind === "warning") return <AlertTriangle size={15} className="text-[#B91C1C]" />;
    return <MessageSquare size={15} className="text-[#7C3AED]" />;
  };

  return (
    <div ref={panelRef} className="relative">
      <button
        type="button"
        aria-label={`Notifications (${unreadCount} unread)`}
        data-testid="notification-bell-btn"
        onClick={() => setOpen((v) => !v)}
        className="relative w-9 h-9 rounded-xl border border-[#E7DEC8] bg-[#FFFDF9] hover:bg-[#FEF3C7] text-[#2A2118] flex items-center justify-center transition-colors cursor-pointer"
      >
        <Bell size={17} />
        {unreadCount > 0 && (
          <span
            data-testid="notification-unread-badge"
            className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-[#B45309] text-white text-[10px] font-bold flex items-center justify-center shadow-xs"
          >
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications panel"
          className="absolute right-0 mt-2 w-[min(92vw,340px)] rounded-2xl border border-[#E7DEC8] bg-[#FFFDF9] shadow-xl overflow-hidden z-50"
        >
          <div className="px-4 py-3 border-b border-[#EFE6D5] flex items-center justify-between bg-[#FAF7F0]">
            <span className="text-sm font-extrabold text-[#2A2118]">Notifications</span>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={markAllRead}
                className="inline-flex items-center gap-1 text-[11px] font-bold text-[#B45309] hover:underline cursor-pointer"
              >
                <CheckCheck size={13} />
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-[#F3EFE6]">
            {items.length === 0 ? (
              <div className="p-6 text-center text-xs text-[#6E5F4E]">
                You are all caught up! No new notifications right now.
              </div>
            ) : (
              items.map((it) => {
                const unread = !seenIds.has(it.id);
                const content = (
                  <div
                    className={`px-4 py-3 flex items-start gap-3 transition-colors ${
                      unread ? "bg-[#FEF3C7]/35 hover:bg-[#FEF3C7]/60" : "hover:bg-[#FAF7F0]"
                    }`}
                  >
                    <div className="w-8 h-8 rounded-xl bg-[#F3EFE6] flex items-center justify-center shrink-0 mt-0.5">
                      {renderIcon(it.kind)}
                    </div>
                    <div className="min-w-0 flex-1 space-y-0.5">
                      <p className="text-xs font-bold text-[#2A2118] flex items-center gap-1.5">
                        <span className="truncate">{it.title}</span>
                        {unread && <span className="w-1.5 h-1.5 rounded-full bg-[#B45309] shrink-0" />}
                      </p>
                      <p className="text-[11px] text-[#6E5F4E] line-clamp-2 leading-relaxed">{it.body}</p>
                    </div>
                  </div>
                );
                return it.href ? (
                  <Link key={it.id} href={it.href} onClick={() => markOneRead(it.id)} className="block">
                    {content}
                  </Link>
                ) : (
                  <button key={it.id} type="button" onClick={() => markOneRead(it.id)} className="w-full text-left cursor-pointer">
                    {content}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
