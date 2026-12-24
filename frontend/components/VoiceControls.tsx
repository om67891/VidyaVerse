"use client";

import React, { useState, useRef, useEffect, useCallback } from "react";
import { Mic, MicOff, Volume2, Square, Loader2 } from "lucide-react";
import type { LanguageCode } from "@/types/contracts";
import {
  clearActiveTtsStopper,
  fetchVakyamAudio,
  registerActiveTtsStopper,
  type VakyamPlayback,
} from "@/lib/vakyamTts";

const SPEECH_LANG_MAP: Record<LanguageCode, string> = {
  en: "en-IN",
  hi: "hi-IN",
  mr: "mr-IN",
};

interface SpeechRecLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function VoiceInputButton({
  language,
  onTranscript,
  onError,
}: {
  language: LanguageCode;
  onTranscript: (text: string) => void;
  onError?: (msg: string) => void;
}) {
  const [listening, setListening] = useState(false);

  const recorder = useRef<SpeechRecLike | null>(null);
  useEffect(() => () => recorder.current?.stop(), []);
  const toggleMic = () => {
    if (listening) {
      if (recorder.current) {
        recorder.current.onresult = () => {};
        recorder.current.stop();
      }
      setListening(false);
      return;
    }
    if (typeof window === "undefined") return;
    const w = window as unknown as {
      SpeechRecognition?: new () => SpeechRecLike;
      webkitSpeechRecognition?: new () => SpeechRecLike;
    };
    const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Ctor) {
      onError?.("Browser speech recognition is unavailable on this browser; type your question directly.");
      return;
    }

    try {
      const rec = new Ctor();
      rec.lang = SPEECH_LANG_MAP[language] || "en-IN";
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      setListening(true);
      rec.onresult = (ev) => {
        const transcript = ev.results?.[0]?.[0]?.transcript || "";
        if (transcript) onTranscript(transcript);
        setListening(false);
      };
      rec.onerror = (ev) => {
        setListening(false);
        onError?.(
          ev.error === "not-allowed"
            ? "Microphone permission was denied. Allow mic access or type your question."
            : `Voice recognition stopped (${ev.error}).`
        );
      };
      rec.onend = () => setListening(false);
      recorder.current = rec;
      rec.start();
    } catch {
      setListening(false);
      onError?.("Could not initialize voice microphone.");
    }
  };

  return (
    <button
      type="button"
      onClick={toggleMic}
      aria-label={listening ? "Cancel voice input" : "Ask by voice"}
      title={`Voice input (${SPEECH_LANG_MAP[language]})`}
      className={`p-2.5 rounded-xl border text-sm transition-colors cursor-pointer ${
        listening
          ? "bg-rose-600 text-white border-rose-600 animate-pulse"
          : "bg-slate-100 hover:bg-slate-200 text-slate-700 border-slate-300"
      }`}
    >
      {listening ? <MicOff size={16} /> : <Mic size={16} />}
    </button>
  );
}

export function SpeakTextButton({
  text,
  language,
  personaId,
  onError,
}: {
  text: string;
  language: LanguageCode;
  personaId?: string | null;
  onError?: (msg: string) => void;
}) {
  const [status, setStatus] = useState<"idle" | "loading" | "playing">("idle");
  const playbackRef = useRef<VakyamPlayback | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const ownerRef = useRef<object>({});

  const stopPlayback = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    if (playbackRef.current) {
      playbackRef.current.dispose();
      playbackRef.current = null;
    }
    setStatus("idle");
    clearActiveTtsStopper(ownerRef.current);
  }, []);

  useEffect(() => () => stopPlayback(), [stopPlayback]);

  const toggleSpeak = async () => {
    if (status === "playing" || status === "loading") {
      stopPlayback();
      return;
    }

    stopPlayback();
    registerActiveTtsStopper(ownerRef.current, stopPlayback);
    const ac = new AbortController();
    abortRef.current = ac;
    setStatus("loading");

    try {
      const playback = await fetchVakyamAudio({
        text,
        personaId,
        language,
        signal: ac.signal,
      });
      if (ac.signal.aborted) {
        playback.dispose();
        return;
      }
      playbackRef.current = playback;
      playback.audio.onended = () => stopPlayback();
      playback.audio.onerror = () => {
        stopPlayback();
        onError?.("Could not play Vakyam AI audio in this browser.");
      };
      setStatus("playing");
      await playback.audio.play();
    } catch (err) {
      if (ac.signal.aborted) return;
      stopPlayback();
      onError?.(err instanceof Error ? err.message : "Vakyam AI TTS failed.");
    } finally {
      if (abortRef.current === ac) abortRef.current = null;
    }
  };

  return (
    <button
      type="button"
      onClick={() => void toggleSpeak()}
      aria-label={
        status === "playing"
          ? "Stop reading aloud"
          : status === "loading"
          ? "Cancel audio loading"
          : "Listen to response"
      }
      data-testid="tts-listen-button"
      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border text-[11px] font-semibold cursor-pointer transition-colors ${
        status === "playing"
          ? "bg-[#FEF3C7] border-[#D97706] text-[#92400E]"
          : "bg-[#FFFDF9] border-[#E7DEC8] text-[#5C4A33] hover:bg-[#FAF7F0] hover:border-[#D97706]"
      }`}
    >
      {status === "loading" ? (
        <Loader2 size={11} className="animate-spin text-[#B45309]" />
      ) : status === "playing" ? (
        <Square size={11} className="text-[#B45309]" />
      ) : (
        <Volume2 size={11} className="text-[#B45309]" />
      )}
      {status === "loading" ? "Loading…" : status === "playing" ? "Stop" : "Listen"}
    </button>
  );
}
