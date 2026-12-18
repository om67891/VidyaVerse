"use client";

import React, { useState, useRef, useEffect } from "react";
import { Mic, MicOff, Volume2, Square } from "lucide-react";
import type { LanguageCode } from "@/types/contracts";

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

export function SpeakTextButton({ text, language }: { text: string; language: LanguageCode }) {
  const [speaking, setSpeaking] = useState(false);

  const toggleSpeak = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const synth = window.speechSynthesis;
    if (speaking) {
      synth.cancel();
      setSpeaking(false);
      return;
    }
    synth.cancel();
    const clean = text.replace(/[#*`_>\[\]]/g, " ").slice(0, 1200);
    const utt = new SpeechSynthesisUtterance(clean);
    utt.lang = SPEECH_LANG_MAP[language] || "en-IN";
    utt.onend = () => setSpeaking(false);
    utt.onerror = () => setSpeaking(false);
    setSpeaking(true);
    synth.speak(utt);
  };

  return (
    <button
      type="button"
      onClick={toggleSpeak}
      aria-label={speaking ? "Stop reading aloud" : "Listen to response"}
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white border border-slate-300 text-[11px] font-medium text-slate-700 hover:bg-slate-100 cursor-pointer"
    >
      {speaking ? <Square size={11} className="text-rose-600" /> : <Volume2 size={11} className="text-indigo-600" />}
      {speaking ? "Stop" : "Listen"}
    </button>
  );
}
