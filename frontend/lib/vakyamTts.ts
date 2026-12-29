/**
 * Shared Vakyam AI (Raaga v1) Text-to-Speech client helper.
 * Calls POST /api/tts/speak (server-side proxy; API key never leaves backend).
 * Strictly Vakyam AI only — NO ElevenLabs or browser speechSynthesis fallback.
 */
import type { LanguageCode } from "@/types/contracts";

function getCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const parts = document.cookie.split("; ");
  for (const part of parts) {
    const idx = part.indexOf("=");
    if (idx > 0 && part.slice(0, idx) === "vidyaverse_csrf") {
      return decodeURIComponent(part.slice(idx + 1));
    }
  }
  return null;
}

export interface VakyamPlayback {
  audio: HTMLAudioElement;
  objectUrl: string;
  voice: string;
  voiceGender: string;
  language: string;
  speed: number;
  tone: string;
  dispose: () => void;
}

let activeStopOwner: object | null = null;
let activeStopCallback: (() => void) | null = null;

export function registerActiveTtsStopper(owner: object, stopFn: () => void): void {
  if (activeStopCallback && activeStopOwner !== owner) {
    try {
      activeStopCallback();
    } catch {}
  }
  activeStopOwner = owner;
  activeStopCallback = stopFn;
}

export function clearActiveTtsStopper(owner: object): void {
  if (activeStopOwner === owner) {
    activeStopOwner = null;
    activeStopCallback = null;
  }
}

export async function fetchVakyamAudio(params: {
  text: string;
  personaId?: string | null;
  language?: LanguageCode | string;
  signal?: AbortSignal;
}): Promise<VakyamPlayback> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  const csrf = getCsrfCookie();
  if (csrf) headers["X-CSRF-Token"] = csrf;

  const lang =
    params.language === "hi" || params.language === "mr" ? params.language : "en";

  const res = await fetch("/api/tts/speak", {
    method: "POST",
    credentials: "include",
    headers,
    signal: params.signal,
    body: JSON.stringify({
      text: params.text,
      persona_id: params.personaId || null,
      language: lang,
    }),
  });

  if (!res.ok) {
    let message = `Vakyam AI TTS failed (HTTP ${res.status}).`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (data?.detail?.message) {
        message = String(data.detail.message);
      }
    } catch {}
    throw new Error(message);
  }

  const blob = await res.blob();
  if (blob.size === 0) {
    throw new Error("Vakyam AI returned empty audio.");
  }
  const objectUrl = URL.createObjectURL(blob);
  const audio = new Audio(objectUrl);
  const voice = res.headers.get("X-TTS-Voice") || "";
  const voiceGender = res.headers.get("X-TTS-Voice-Gender") || "male";
  const language = res.headers.get("X-TTS-Language") || "";
  const speed = Number(res.headers.get("X-TTS-Speed") || "1") || 1;
  const tone = res.headers.get("X-TTS-Tone") || "";

  let disposed = false;
  const dispose = () => {
    if (disposed) return;
    disposed = true;
    try {
      audio.pause();
      audio.src = "";
    } catch {}
    URL.revokeObjectURL(objectUrl);
  };

  return { audio, objectUrl, voice, voiceGender, language, speed, tone, dispose };
}
