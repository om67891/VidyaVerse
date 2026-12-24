"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { PlayCircle, ShieldAlert, Video, AlertTriangle, ExternalLink, RotateCcw } from "lucide-react";
import { api } from "@/lib/api";
import type { Std4VideoInfo } from "@/types/contracts";

interface VideoPlayerSectionProps {
  subjectId: string;
  chapterId: string;
  initialVideo: Std4VideoInfo;
  onBeforePlay?: () => void;
}

type YTPlayerInstance = {
  getCurrentTime?: () => number;
  getPlayerState?: () => number;
  destroy?: () => void;
};

declare global {
  interface Window {
    YT?: {
      Player: new (
        el: string | HTMLElement,
        opts: Record<string, unknown>
      ) => YTPlayerInstance;
    };
    onYouTubeIframeAPIReady?: () => void;
    __vvYtApiCallbacks?: Array<() => void>;
  }
}

const UNPLAYABLE_ERROR_CODES = new Set([100, 101, 150]);

function loadYouTubeIframeApi(onReady: () => void): void {
  if (typeof window === "undefined") return;
  if (window.YT?.Player) {
    onReady();
    return;
  }

  if (!window.__vvYtApiCallbacks) {
    window.__vvYtApiCallbacks = [];
  }
  window.__vvYtApiCallbacks.push(onReady);

  const prevHandler = window.onYouTubeIframeAPIReady;
  window.onYouTubeIframeAPIReady = () => {
    prevHandler?.();
    const queue = window.__vvYtApiCallbacks || [];
    window.__vvYtApiCallbacks = [];
    for (const cb of queue) {
      try {
        cb();
      } catch {}
    }
  };

  if (!document.querySelector('script[src="https://www.youtube.com/iframe_api"]')) {
    const tag = document.createElement("script");
    tag.src = "https://www.youtube.com/iframe_api";
    tag.async = true;
    document.head.appendChild(tag);
  }
}

function getEmbedErrorDescription(code: number | null): string {
  switch (code) {
    case 2:
      return "The video link had an invalid parameter. Please try again or open it on YouTube.";
    case 5:
      return "Your browser encountered an HTML5 video playback error. Please retry or open it on YouTube.";
    case 100:
      return "This video was removed or made private by its creator.";
    case 101:
    case 150:
      return "The video owner has disabled embedded playback on other sites.";
    case 153:
      return "YouTube blocked the embedded player configuration. You can retry or open the video directly on YouTube.";
    default:
      return "The embedded player could not load this video right now. You can retry or open it on YouTube.";
  }
}

export default function VideoPlayerSection({
  subjectId,
  chapterId,
  initialVideo,
  onBeforePlay,
}: VideoPlayerSectionProps) {
  const [video, setVideo] = useState<Std4VideoInfo>(initialVideo);
  const [playerLaunched, setPlayerLaunched] = useState(false);
  const [embedBroken, setEmbedBroken] = useState(false);
  const [embedErrorCode, setEmbedErrorCode] = useState<number | null>(null);
  const [retryTick, setRetryTick] = useState(0);
  const [watchedSeconds, setWatchedSeconds] = useState<number>(initialVideo.student_watch_seconds || 0);
  const [watchedHms, setWatchedHms] = useState<string>(initialVideo.student_watch_hms || "Tracking unavailable");

  const playerHostRef = useRef<HTMLDivElement>(null);
  const ytPlayerRef = useRef<YTPlayerInstance | null>(null);
  const isPlayingRef = useRef<boolean>(false);
  const pendingSecondsRef = useRef<number>(0);
  const maxPosReachedRef = useRef<number>(initialVideo.last_position_seconds || 0);
  const hasEndedOnceRef = useRef<boolean>(false);

  // Keep latest callbacks in refs so parent re-renders NEVER tear down/recreate the YouTube player.
  const onBeforePlayRef = useRef<(() => void) | undefined>(onBeforePlay);
  useEffect(() => {
    onBeforePlayRef.current = onBeforePlay;
  }, [onBeforePlay]);

  const flushWatchTime = useCallback(async () => {
    if (!video.tracking_allowed || !video.youtube_video_id) return;
    const sec = Math.min(30, pendingSecondsRef.current);
    if (sec <= 0) return;
    pendingSecondsRef.current -= sec;

    let pos = 0;
    try {
      pos = ytPlayerRef.current?.getCurrentTime?.() || 0;
    } catch {}
    const isReplay =
      hasEndedOnceRef.current || (maxPosReachedRef.current > 5 && pos + 3 < maxPosReachedRef.current);
    if (pos > maxPosReachedRef.current) maxPosReachedRef.current = pos;

    try {
      const res = await api.trackChapterVideo(chapterId, {
        subject_id: subjectId,
        video_id: video.youtube_video_id,
        delta_seconds: sec,
        position_seconds: pos,
        is_replay: isReplay,
        client_event_id: crypto.randomUUID(),
      });
      setWatchedSeconds(res.watched_seconds);
      setWatchedHms(res.watched_hms);
    } catch {}
  }, [chapterId, subjectId, video.tracking_allowed, video.youtube_video_id]);

  const flushWatchTimeRef = useRef(flushWatchTime);
  useEffect(() => {
    flushWatchTimeRef.current = flushWatchTime;
  }, [flushWatchTime]);

  const trackingAllowedRef = useRef<boolean>(video.tracking_allowed);
  useEffect(() => {
    trackingAllowedRef.current = video.tracking_allowed;
  }, [video.tracking_allowed]);

  // Strict real elapsed playing + visible second counter (only when tracking is permitted)
  useEffect(() => {
    if (!playerLaunched || !video.tracking_allowed) return;

    const timer = window.setInterval(() => {
      if (isPlayingRef.current && document.visibilityState === "visible") {
        pendingSecondsRef.current += 1;
        if (pendingSecondsRef.current >= 5) {
          void flushWatchTimeRef.current();
        }
      }
    }, 1000);

    const onVisibility = () => {
      if (document.visibilityState === "hidden") {
        void flushWatchTimeRef.current();
      }
    };

    const onPageHide = () => {
      void flushWatchTimeRef.current();
    };

    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("pagehide", onPageHide);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pagehide", onPageHide);
      void flushWatchTimeRef.current();
    };
  }, [playerLaunched, video.tracking_allowed]);

  // Mount an imperatively created iframe inside a React-owned empty host div.
  // This guarantees strict-origin-when-cross-origin referrer policy on the very first request
  // (preventing YouTube Error 153), works even if iframe_api is slow/blocked, and stays safe in StrictMode.
  useEffect(() => {
    if (!playerLaunched || !video.can_play || !video.youtube_video_id || embedBroken) return;
    const host = playerHostRef.current;
    if (!host) return;

    let cancelled = false;
    host.innerHTML = "";

    const iframe = document.createElement("iframe");
    const params = new URLSearchParams({
      enablejsapi: "1",
      rel: "0",
      playsinline: "1",
      autoplay: "0",
    });
    if (typeof window !== "undefined" && window.location.origin.startsWith("http")) {
      params.set("origin", window.location.origin);
    }

    iframe.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(video.youtube_video_id)}?${params.toString()}`;
    iframe.title = video.title || "Chapter Video";
    iframe.className = "w-full h-full border-0 block";
    iframe.width = "100%";
    iframe.height = "100%";
    iframe.allow =
      "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    iframe.allowFullscreen = true;
    iframe.referrerPolicy = "strict-origin-when-cross-origin";
    host.appendChild(iframe);

    const attachApi = () => {
      if (cancelled || !window.YT?.Player || !iframe.isConnected) return;
      try {
        ytPlayerRef.current = new window.YT.Player(iframe, {
          events: {
            onStateChange: (ev: { data: number }) => {
              // 1=PLAYING, 2=PAUSED, 3=BUFFERING, 0=ENDED
              if (ev.data === 1) {
                onBeforePlayRef.current?.();
                isPlayingRef.current = true;
              } else {
                isPlayingRef.current = false;
                if (ev.data === 0) hasEndedOnceRef.current = true;
                if (trackingAllowedRef.current) {
                  void flushWatchTimeRef.current();
                }
              }
            },
            onError: async (ev: { data?: number }) => {
              if (cancelled) return;
              const code = typeof ev?.data === "number" ? ev.data : null;
              isPlayingRef.current = false;
              setEmbedErrorCode(code);
              setEmbedBroken(true);

              // Only flag/swap in DB for genuine unplayable/non-embeddable errors, never transient/config codes.
              if (code !== null && UNPLAYABLE_ERROR_CODES.has(code)) {
                try {
                  const rep = await api.reportBrokenVideo(chapterId, subjectId, `iframe_error_${code}`);
                  if (!cancelled && rep.swapped && rep.new_video_id) {
                    setVideo((prev) => ({
                      ...prev,
                      youtube_video_id: rep.new_video_id!,
                      review_status: "approved",
                    }));
                    setEmbedErrorCode(null);
                    setEmbedBroken(false);
                  }
                } catch {}
              }
            },
          },
        });
      } catch {
        // Keep the working iframe even if optional JS API attachment fails.
      }
    };

    loadYouTubeIframeApi(attachApi);

    return () => {
      cancelled = true;
      isPlayingRef.current = false;
      try {
        ytPlayerRef.current?.destroy?.();
      } catch {}
      ytPlayerRef.current = null;
      host.innerHTML = "";
    };
  }, [playerLaunched, video.can_play, video.youtube_video_id, video.title, embedBroken, retryTick, chapterId, subjectId]);

  const watchUrl = video.youtube_video_id
    ? `https://www.youtube.com/watch?v=${encodeURIComponent(video.youtube_video_id)}`
    : "";

  return (
    <section
      aria-label="Optional Chapter Video"
      data-testid="std4-video-section"
      className="bg-[#FFFDF9]/70 backdrop-blur-md rounded-3xl p-5 sm:p-6 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-full bg-[#FEF3C7] text-[#B45309] flex items-center justify-center">
            <Video size={18} />
          </div>
          <div>
            <h3 className="text-base font-extrabold text-[#2A2118]">
              {video.title || "Chapter Video"} <span className="font-medium text-[#7D6C58]">(Optional)</span>
            </h3>
            <p className="text-xs text-[#6E5F4E]">
              Watching the video is optional and never blocks your chapter test.
            </p>
          </div>
        </div>

        <span
          data-testid="video-tracking-status"
          className={`px-3 py-1 rounded-full text-xs font-bold ${
            video.tracking_allowed
              ? "bg-[#ECFDF5] text-[#047857]"
              : "bg-[#F3EFE6] text-[#6E5F4E]"
          }`}
        >
          {video.tracking_allowed ? `Watched: ${watchedHms} (${watchedSeconds}s)` : "Tracking unavailable"}
        </span>
      </div>

      {!video.tracking_allowed && (
        <div className="rounded-2xl bg-[#F3EFE6]/75 px-3.5 py-2 text-xs text-[#5C4A33] flex items-center gap-2">
          <ShieldAlert size={15} className="text-[#8B7862] shrink-0" />
          <span>
            Tracking unavailable: child-safe privacy rules disable watch-time tracking for Made-for-Kids or unverified videos.
          </span>
        </div>
      )}

      {!video.can_play ? (
        <div className="rounded-2xl bg-[#FEF3C7]/45 px-4 py-3.5 text-sm text-[#5C4A33] flex items-start gap-3">
          <AlertTriangle size={18} className="text-[#B45309] shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <p className="font-bold text-[#2A2118]">Video coming soon</p>
            <p className="text-xs text-[#6E5F4E]">
              {video.fallback_message ||
                "You can explore all 10 interactive slides above and take the chapter test anytime."}
            </p>
          </div>
        </div>
      ) : embedBroken ? (
        <div className="rounded-2xl bg-[#FEF3C7]/55 px-4 py-4 text-sm text-[#5C4A33] flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3 min-w-0">
            <AlertTriangle size={18} className="text-[#B45309] shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="font-bold text-[#2A2118]">
                Could not play embedded video{embedErrorCode !== null ? ` (Error ${embedErrorCode})` : ""}
              </p>
              <p className="text-xs text-[#6E5F4E]">{getEmbedErrorDescription(embedErrorCode)}</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setEmbedErrorCode(null);
                setEmbedBroken(false);
                setRetryTick((t) => t + 1);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-white text-[#2A2118] text-xs font-bold border border-[#E5DAC8] hover:bg-[#FAF7F0] cursor-pointer"
            >
              <RotateCcw size={14} />
              <span>Retry</span>
            </button>
            {watchUrl && (
              <a
                href={watchUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full bg-[#B45309] hover:bg-[#92400E] text-white text-xs font-bold"
              >
                <ExternalLink size={14} />
                <span>Watch on YouTube</span>
              </a>
            )}
          </div>
        </div>
      ) : !playerLaunched ? (
        <div className="rounded-2xl bg-[#F3EFE6] text-[#2A2118] p-8 text-center space-y-4">
          <p className="text-sm font-semibold text-[#5C4A33]">
            Click below to load and play the verified chapter video ({video.channel_title || "YouTube"}).
          </p>
          <button
            type="button"
            onClick={() => {
              onBeforePlayRef.current?.();
              setPlayerLaunched(true);
            }}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-full bg-[#B45309] hover:bg-[#92400E] text-white text-sm font-bold cursor-pointer min-h-[46px] shadow-sm transition-transform hover:scale-105"
          >
            <PlayCircle size={20} />
            <span>Load & Watch Chapter Video</span>
          </button>
        </div>
      ) : (
        <div className="aspect-video w-full rounded-2xl overflow-hidden bg-[#2A2118]">
          <div ref={playerHostRef} className="w-full h-full" />
        </div>
      )}
    </section>
  );
}
