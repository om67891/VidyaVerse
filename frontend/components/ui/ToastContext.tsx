"use client";

import React, { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { AlertTriangle, Bell, CheckCircle2, Info, X, XCircle } from "lucide-react";

export type ToastVariant = "info" | "success" | "warning" | "error";

export interface ToastItem {
  id: string;
  title: string;
  message?: string;
  variant: ToastVariant;
  durationMs: number;
}

interface ToastContextValue {
  addToast: (opts: { title: string; message?: string; variant?: ToastVariant; durationMs?: number }) => string;
  dismissToast: (id: string) => void;
  info: (title: string, message?: string) => string;
  success: (title: string, message?: string) => string;
  warning: (title: string, message?: string) => string;
  error: (title: string, message?: string) => string;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const VARIANT_STYLES: Record<
  ToastVariant,
  { wrap: string; iconWrap: string; Icon: React.ComponentType<{ size?: number }> }
> = {
  info: {
    wrap: "bg-[#FFFDF9] border-[#E7DEC8] text-[#2A2118]",
    iconWrap: "bg-[#FEF3C7] text-[#B45309]",
    Icon: Info,
  },
  success: {
    wrap: "bg-[#FFFDF9] border-[#A7F3D0] text-[#2A2118]",
    iconWrap: "bg-[#ECFDF5] text-[#047857]",
    Icon: CheckCircle2,
  },
  warning: {
    wrap: "bg-[#FFFBEB] border-[#FCD34D] text-[#451A03]",
    iconWrap: "bg-[#FEF3C7] text-[#B45309]",
    Icon: AlertTriangle,
  },
  error: {
    wrap: "bg-[#FEF2F2] border-[#FECACA] text-[#7F1D1D]",
    iconWrap: "bg-[#FEE2E2] text-[#B91C1C]",
    Icon: XCircle,
  },
};

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const timersRef = useRef<Map<string, number>>(new Map());

  const dismissToast = useCallback((id: string) => {
    const t = timersRef.current.get(id);
    if (t) {
      window.clearTimeout(t);
      timersRef.current.delete(id);
    }
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const addToast = useCallback(
    ({
      title,
      message,
      variant = "info",
      durationMs = 5000,
    }: {
      title: string;
      message?: string;
      variant?: ToastVariant;
      durationMs?: number;
    }) => {
      const id = `toast_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      const item: ToastItem = { id, title, message, variant, durationMs };
      setToasts((prev) => [...prev.slice(-4), item]);
      if (durationMs > 0) {
        const timer = window.setTimeout(() => dismissToast(id), durationMs);
        timersRef.current.set(id, timer);
      }
      return id;
    },
    [dismissToast]
  );

  const value = useMemo<ToastContextValue>(
    () => ({
      addToast,
      dismissToast,
      info: (title, message) => addToast({ title, message, variant: "info" }),
      success: (title, message) => addToast({ title, message, variant: "success" }),
      warning: (title, message) => addToast({ title, message, variant: "warning", durationMs: 6500 }),
      error: (title, message) => addToast({ title, message, variant: "error", durationMs: 7000 }),
    }),
    [addToast, dismissToast]
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        aria-label="Notifications"
        className="fixed top-20 right-4 z-[90] flex flex-col gap-2.5 w-[min(92vw,360px)] pointer-events-none"
      >
        {toasts.map((item) => {
          const style = VARIANT_STYLES[item.variant];
          const IconComp = item.variant === "info" ? Bell : style.Icon;
          return (
            <div
              key={item.id}
              role={item.variant === "error" || item.variant === "warning" ? "alert" : "status"}
              className={`pointer-events-auto rounded-2xl border px-3.5 py-3 shadow-lg flex items-start gap-3 animate-stage-in ${style.wrap}`}
            >
              <div className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 ${style.iconWrap}`}>
                <IconComp size={16} />
              </div>
              <div className="min-w-0 flex-1 space-y-0.5">
                <p className="text-xs font-extrabold leading-snug">{item.title}</p>
                {item.message && (
                  <p className="text-[11px] opacity-85 leading-relaxed break-words">{item.message}</p>
                )}
              </div>
              <button
                type="button"
                aria-label="Dismiss notification"
                onClick={() => dismissToast(item.id)}
                className="p-1 rounded-lg opacity-60 hover:opacity-100 cursor-pointer shrink-0"
              >
                <X size={14} />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used inside ToastProvider");
  }
  return ctx;
}
