"use client";

import React, { useEffect, useState, useRef } from "react";
import {
  Laptop,
  Sparkles,
  Cloud,
  Check,
  ChevronDown,
  AlertCircle,
  Cpu,
  Key,
} from "lucide-react";
import { api } from "@/lib/api";
import type { LLMProviderInfo, LLMProvidersResponse } from "@/types";

interface ProviderSwitcherProps {
  variant?: "navbar" | "compact";
  className?: string;
}

export default function ProviderSwitcher({
  variant = "navbar",
  className = "",
}: ProviderSwitcherProps) {
  const [data, setData] = useState<LLMProvidersResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    async function loadInitial() {
      try {
        const res = await api.getProviders();
        if (active) setData(res);
      } catch (e) {
        console.warn("Failed to fetch LLM providers:", e);
      }
    }
    void loadInitial();

    // Listen to global event if another component switched providers
    const handleProviderChange = () => {
      void api.getProviders().then((res) => {
        if (active) setData(res);
      }).catch((e) => console.warn("Failed to fetch LLM providers:", e));
    };
    window.addEventListener("vidyaverse:provider-changed", handleProviderChange);
    return () => {
      active = false;
      window.removeEventListener("vidyaverse:provider-changed", handleProviderChange);
    };
  }, []);

  // Close dropdown on outside click
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }
    if (isOpen) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [isOpen]);

  const handleSelect = async (provider: LLMProviderInfo) => {
    setLoading(true);
    setNotice(null);
    try {
      const res = await api.setProvider(provider.id);
      setData(res);
      window.dispatchEvent(new CustomEvent("vidyaverse:provider-changed"));

      if (!provider.is_configured) {
        if (provider.id === "kimi") {
          setNotice("Moonshot AI Kimi selected (requires MOONSHOT_API_KEY in .env).");
        } else {
          setNotice(provider.description || "This provider is disabled in Kimi-only prototype mode.");
        }
      } else {
        setIsOpen(false);
      }
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "Failed to switch provider");
    } finally {
      setLoading(false);
    }
  };

  const activeProvider = data?.providers.find((p) => p.is_active) || {
    id: data?.active_provider || "kimi",
    name: "Moonshot AI Kimi",
    short_name: "Kimi",
    model: data?.active_model || "kimi-k2.5",
    badge: "Kimi-Only Primary",
    is_configured: false,
  };

  const getProviderIcon = (id: string, size = 15) => {
    switch (id) {
      case "kimi":
        return <Sparkles size={size} className="text-indigo-600" />;
      case "gemini":
        return <Sparkles size={size} className="text-amber-500" />;
      case "cloudflare":
        return <Cloud size={size} className="text-orange-500" />;
      case "ollama":
      default:
        return <Laptop size={size} className="text-blue-500" />;
    }
  };

  const isCompact = variant === "compact";

  return (
    <div className={`relative inline-block text-left ${className}`} ref={dropdownRef}>
      {/* Trigger Button */}
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        disabled={loading}
        title="Active LLM Provider: Moonshot AI Kimi (Kimi-only prototype mode)"
        className={`flex items-center gap-1.5 transition-all duration-150 rounded-lg border font-medium ${
          isCompact
            ? "px-2.5 py-1 text-xs bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-700 shadow-xs"
            : "px-3 py-1.5 text-xs bg-white hover:bg-slate-50 border-slate-200 text-slate-800 shadow-xs"
        }`}
      >
        <span className="flex items-center justify-center">
          {getProviderIcon(activeProvider.id, isCompact ? 13 : 14)}
        </span>
        <span className="font-semibold text-slate-800 truncate max-w-[130px]">
          {activeProvider.short_name || activeProvider.name}
        </span>
        <span
          className={`px-1.5 py-0.2 text-[9px] font-bold rounded uppercase ${
            activeProvider.id === "gemini"
              ? "bg-amber-100 text-amber-800"
              : activeProvider.id === "cloudflare"
              ? "bg-orange-100 text-orange-800"
              : "bg-blue-100 text-blue-800"
          }`}
        >
          {activeProvider.id === "gemini"
            ? "Gemini"
            : activeProvider.id === "cloudflare"
            ? "Kimi K2.7"
            : "Local"}
        </span>
        <ChevronDown
          size={12}
          className={`text-slate-400 transition-transform ${isOpen ? "rotate-180" : ""}`}
        />
      </button>

      {/* Floating Dropdown */}
      {isOpen && (
        <div
          className="absolute right-0 mt-2 w-80 rounded-xl bg-white shadow-xl border border-slate-200 z-50 p-2 text-slate-800 animate-in fade-in zoom-in-95 duration-100"
          style={{ minWidth: "300px" }}
        >
          <div className="px-2.5 py-2 border-b border-slate-100 flex items-center justify-between">
            <div>
              <p className="text-xs font-bold text-slate-900">LLM Inference Engine</p>
              <p className="text-[11px] text-slate-500">Switch provider dynamically at runtime</p>
            </div>
            <Cpu size={16} className="text-slate-400" />
          </div>

          {notice && (
            <div className="m-2 p-2 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-[11px] flex items-start gap-1.5">
              <AlertCircle size={14} className="shrink-0 mt-0.5 text-amber-600" />
              <div className="flex-1">
                <span>{notice}</span>
                <button
                  type="button"
                  onClick={() => setNotice(null)}
                  className="block mt-1 font-bold text-amber-900 underline cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            </div>
          )}

          <div className="py-1 space-y-1">
            {data?.providers.map((p) => {
              const isSelected = p.is_active;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => handleSelect(p)}
                  className={`w-full text-left p-2.5 rounded-lg transition-colors flex items-start justify-between gap-2 ${
                    isSelected
                      ? "bg-blue-50/80 border border-blue-200"
                      : "hover:bg-slate-50 border border-transparent"
                  }`}
                >
                  <div className="flex items-start gap-2.5">
                    <div className="mt-0.5 p-1 rounded-md bg-white border border-slate-200 shadow-2xs">
                      {getProviderIcon(p.id, 16)}
                    </div>
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-xs font-bold text-slate-900">{p.name}</span>
                        <span
                          className={`text-[10px] px-1.5 py-0.2 rounded font-semibold ${
                            p.id === "gemini"
                              ? "bg-amber-100 text-amber-700"
                              : p.id === "cloudflare"
                              ? "bg-orange-100 text-orange-700"
                              : "bg-blue-100 text-blue-700"
                          }`}
                        >
                          {p.badge}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500 font-mono mt-0.5">{p.model}</p>
                      {!p.is_configured && (
                        <div className="flex items-center gap-1 mt-1 text-[10px] text-amber-600 font-medium">
                          <Key size={10} />
                          <span>Requires credentials in .env</span>
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="pt-1">
                    {isSelected ? (
                      <div className="w-5 h-5 rounded-full bg-blue-600 text-white flex items-center justify-center">
                        <Check size={12} strokeWidth={3} />
                      </div>
                    ) : (
                      <div className="w-5 h-5 rounded-full border border-slate-300 hover:border-slate-400" />
                    )}
                  </div>
                </button>
              );
            })}
          </div>

          <div className="mt-1 pt-2 border-t border-slate-100 px-2 py-1 text-[10px] text-slate-500 flex items-center justify-between">
            <span>Selection saved to <code className="text-slate-700 font-mono">.env</code></span>
            <span className="text-emerald-600 font-semibold">Active & Live</span>
          </div>
        </div>
      )}
    </div>
  );
}
