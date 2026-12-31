"use client";

import React, { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import {
  BookOpen,
  Check,
  ChevronLeft,
  ChevronRight,
  Lightbulb,
  ListChecks,
  Loader2,
  LockOpen,
  Maximize,
  Minimize,
  Play,
  RotateCcw,
  Sparkles,
  Volume2,
  VolumeX,
} from "lucide-react";
import {
  OPTION_LETTERS,
  OPTION_LETTERS_EN,
  formatMarathiStars,
  toMarathiNum,
  validateStoryQuiz,
  type StandardStoryQuizQuestion,
  type StoryQuizDefinition,
  type StoryQuizQuestion,
} from "@/data/marathiChapter01Quiz";
import {
  buildSpeechSummary,
  createInitialDraft,
  createSolvedDraft,
  evaluateInteractive,
  type InteractiveDraft,
  type MathsInteractiveQuestion,
  type MathsQuizQuestion,
} from "@/data/mathsChapter01Quiz";
import NumberHuntGame from "@/components/std4/maths-quiz/NumberHuntGame";
import DigitBuilderGame from "@/components/std4/maths-quiz/DigitBuilderGame";
import PlaceValuePairsGame from "@/components/std4/maths-quiz/PlaceValuePairsGame";
import BicycleShopGame from "@/components/std4/maths-quiz/BicycleShopGame";
import PeakChallengeGame from "@/components/std4/maths-quiz/PeakChallengeGame";
import TreasureLockGame from "@/components/std4/maths-quiz/TreasureLockGame";
import { fetchVakyamAudio } from "@/lib/vakyamTts";

export type QuizPhase = "invitation" | "asking" | "retry" | "resolved" | "results" | "review";

type QuestionAttempt = {
  attempts: number[];
  earnedStar: boolean;
  firstTryCorrect?: boolean;
  outcome: "pending" | "first_try_correct" | "retry_correct" | "missed_twice";
  filledIndex: number | null;
  draft?: InteractiveDraft;
  retryMessage?: string;
};

type QuizState = {
  phase: QuizPhase;
  currentIndex: number;
  reviewIndex: number;
  records: Record<string, QuestionAttempt>;
  started: boolean;
  completed: boolean;
  lastError: boolean;
};

type QuizAction =
  | { type: "START" }
  | { type: "RESUME" }
  | { type: "SELECT"; question: StandardStoryQuizQuestion; index: number; practiceMode: boolean }
  | { type: "CLEAR_WRONG_BLANK"; questionId: string }
  | { type: "UPDATE_DRAFT"; questionId: string; draft: InteractiveDraft }
  | { type: "RESET_CURRENT"; question: MathsInteractiveQuestion }
  | { type: "SUBMIT_INTERACTIVE"; question: MathsInteractiveQuestion; draft: InteractiveDraft }
  | { type: "NEXT"; total: number }
  | { type: "OPEN_REVIEW" }
  | { type: "REVIEW_PREV" }
  | { type: "REVIEW_NEXT"; total: number }
  | { type: "BACK_TO_RESULTS" }
  | { type: "REPLAY" }
  | { type: "SET_ERROR"; value: boolean };

function isStandardQuestion(q: StoryQuizQuestion): q is StandardStoryQuizQuestion {
  return q.type === "fill_blank" || q.type === "mcq";
}

function emptyRecord(q?: StoryQuizQuestion): QuestionAttempt {
  return {
    attempts: [],
    earnedStar: false,
    firstTryCorrect: false,
    outcome: "pending",
    filledIndex: null,
    draft: q && !isStandardQuestion(q) ? createInitialDraft(q) : undefined,
    retryMessage: undefined,
  };
}

function initialState(saved?: Partial<QuizState> | null, total = 10): QuizState {
  if (saved && typeof saved === "object" && saved.records && typeof saved.records === "object") {
    const idx =
      typeof saved.currentIndex === "number" && saved.currentIndex >= 0 && saved.currentIndex < total
        ? saved.currentIndex
        : 0;
    return {
      phase: "invitation",
      currentIndex: idx,
      reviewIndex: 0,
      records: saved.records,
      started: Boolean(saved.started),
      completed: Boolean(saved.completed),
      lastError: false,
    };
  }
  return {
    phase: "invitation",
    currentIndex: 0,
    reviewIndex: 0,
    records: {},
    started: false,
    completed: false,
    lastError: false,
  };
}

function quizReducer(state: QuizState, action: QuizAction): QuizState {
  switch (action.type) {
    case "START":
      return {
        ...state,
        phase: "asking",
        started: true,
        currentIndex: state.completed ? 0 : state.currentIndex,
        records: state.completed ? {} : state.records,
        completed: state.completed ? false : state.completed,
      };
    case "RESUME": {
      if (state.completed) return { ...state, phase: "results" };
      return { ...state, phase: "asking", started: true };
    }
    case "SELECT": {
      if (state.phase !== "asking" && state.phase !== "retry") return state;
      const q = action.question;
      const prev = state.records[q.id] || emptyRecord(q);
      if (prev.outcome !== "pending") return state;
      if (prev.attempts.includes(action.index)) return state;
      if (action.index < 0 || action.index > 3) return state;

      const attempts = [...prev.attempts, action.index];
      const isCorrect = action.index === q.correctIndex;

      if (attempts.length === 1 && isCorrect) {
        return {
          ...state,
          phase: "resolved",
          records: {
            ...state.records,
            [q.id]: {
              ...prev,
              attempts,
              earnedStar: true,
              firstTryCorrect: true,
              outcome: "first_try_correct",
              filledIndex: action.index,
              retryMessage: undefined,
            },
          },
        };
      }
      if (action.practiceMode) {
        if (isCorrect) {
          return {
            ...state,
            phase: "resolved",
            records: {
              ...state.records,
              [q.id]: {
                ...prev,
                attempts,
                earnedStar: true,
                firstTryCorrect: false,
                outcome: "retry_correct",
                filledIndex: action.index,
                retryMessage: undefined,
              },
            },
          };
        }
        return {
          ...state,
          phase: "retry",
          records: {
            ...state.records,
            [q.id]: {
              ...prev,
              attempts,
              earnedStar: false,
              firstTryCorrect: false,
              outcome: "pending",
              filledIndex: action.index,
              retryMessage: q.hint,
            },
          },
        };
      }
      // Classic first_try scoring (Marathi, English, EVS-1 unchanged)
      if (attempts.length === 1 && !isCorrect) {
        return {
          ...state,
          phase: "retry",
          records: {
            ...state.records,
            [q.id]: {
              ...prev,
              attempts,
              earnedStar: false,
              firstTryCorrect: false,
              outcome: "pending",
              filledIndex: action.index,
            },
          },
        };
      }
      if (isCorrect) {
        return {
          ...state,
          phase: "resolved",
          records: {
            ...state.records,
            [q.id]: {
              ...prev,
              attempts,
              earnedStar: false,
              firstTryCorrect: false,
              outcome: "retry_correct",
              filledIndex: action.index,
            },
          },
        };
      }
      return {
        ...state,
        phase: "resolved",
        records: {
          ...state.records,
          [q.id]: {
            ...prev,
            attempts,
            earnedStar: false,
            firstTryCorrect: false,
            outcome: "missed_twice",
            filledIndex: q.correctIndex,
          },
        },
      };
    }
    case "CLEAR_WRONG_BLANK": {
      const prev = state.records[action.questionId];
      if (!prev || prev.outcome !== "pending" || prev.filledIndex === null) return state;
      return {
        ...state,
        records: {
          ...state.records,
          [action.questionId]: { ...prev, filledIndex: null },
        },
      };
    }
    case "UPDATE_DRAFT": {
      if (state.phase !== "asking" && state.phase !== "retry") return state;
      const prev = state.records[action.questionId] || emptyRecord();
      if (prev.outcome !== "pending") return state;
      return {
        ...state,
        records: {
          ...state.records,
          [action.questionId]: {
            ...prev,
            draft: action.draft,
            retryMessage: undefined,
          },
        },
      };
    }
    case "RESET_CURRENT": {
      if (state.phase !== "asking" && state.phase !== "retry") return state;
      const prev = state.records[action.question.id] || emptyRecord(action.question);
      if (prev.outcome !== "pending") return state;
      return {
        ...state,
        phase: "asking",
        records: {
          ...state.records,
          [action.question.id]: {
            ...prev,
            draft: createInitialDraft(action.question),
            retryMessage: undefined,
          },
        },
      };
    }
    case "SUBMIT_INTERACTIVE": {
      if (state.phase !== "asking" && state.phase !== "retry") return state;
      const q = action.question;
      const prev = state.records[q.id] || emptyRecord(q);
      // Strict guard: never re-award on double-tap, refresh, review, or repeated submission
      if (prev.outcome !== "pending") return state;
      const result = evaluateInteractive(q, action.draft);
      if (!result.countsAsAttempt) {
        return {
          ...state,
          phase: "retry",
          records: {
            ...state.records,
            [q.id]: {
              ...prev,
              draft: action.draft,
              retryMessage: result.message,
            },
          },
        };
      }
      const nextAttempts = [...prev.attempts, prev.attempts.length + 1];
      if (result.ok) {
        const isFirst = nextAttempts.length === 1;
        return {
          ...state,
          phase: "resolved",
          records: {
            ...state.records,
            [q.id]: {
              ...prev,
              attempts: nextAttempts,
              earnedStar: true,
              firstTryCorrect: isFirst,
              outcome: isFirst ? "first_try_correct" : "retry_correct",
              draft: action.draft,
              retryMessage: undefined,
            },
          },
        };
      }
      return {
        ...state,
        phase: "retry",
        records: {
          ...state.records,
          [q.id]: {
            ...prev,
            attempts: nextAttempts,
            earnedStar: false,
            firstTryCorrect: false,
            outcome: "pending",
            draft: action.draft,
            retryMessage: result.message,
          },
        },
      };
    }
    case "NEXT": {
      if (state.phase !== "resolved") return state;
      if (state.currentIndex + 1 >= action.total) {
        return { ...state, phase: "results", completed: true };
      }
      return {
        ...state,
        phase: "asking",
        currentIndex: state.currentIndex + 1,
      };
    }
    case "OPEN_REVIEW":
      return { ...state, phase: "review", reviewIndex: 0 };
    case "REVIEW_PREV":
      return { ...state, reviewIndex: Math.max(0, state.reviewIndex - 1) };
    case "REVIEW_NEXT":
      return { ...state, reviewIndex: Math.min(action.total - 1, state.reviewIndex + 1) };
    case "BACK_TO_RESULTS":
      return { ...state, phase: "results" };
    case "REPLAY":
      return {
        phase: "asking",
        currentIndex: 0,
        reviewIndex: 0,
        records: {},
        started: true,
        completed: false,
        lastError: false,
      };
    case "SET_ERROR":
      return { ...state, lastError: action.value };
    default:
      return state;
  }
}

function playGentleChime(muted: boolean) {
  if (muted || typeof window === "undefined") return;
  try {
    const AC =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AC) return;
    const ctx = new AC();
    const now = ctx.currentTime;
    [523.25, 659.25, 783.99].forEach((f, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(f, now + idx * 0.06);
      gain.gain.setValueAtTime(0.0001, now + idx * 0.06);
      gain.gain.exponentialRampToValueAtTime(0.06, now + idx * 0.06 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.06 + 0.24);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + idx * 0.06);
      osc.stop(now + idx * 0.06 + 0.26);
    });
    window.setTimeout(() => void ctx.close().catch(() => {}), 600);
  } catch {}
}

function StarOutlineSvg({ variant }: { variant: "upcoming" | "current" | "missed" }) {
  const stroke =
    variant === "current"
      ? "#FFD16D"
      : variant === "missed"
      ? "rgba(255, 209, 109, 0.45)"
      : "rgba(219, 230, 247, 0.55)";
  const fill = variant === "current" ? "rgba(255, 209, 109, 0.14)" : "rgba(16, 30, 52, 0.45)";
  const sw = variant === "current" ? 3 : 2.2;
  return (
    <svg viewBox="0 0 64 64" width="100%" height="100%" aria-hidden="true">
      <path
        d="M32 6L39.5 21.2L56.3 23.6L44.1 35.4L47 52.1L32 44.2L17 52.1L19.9 35.4L7.7 23.6L24.5 21.2L32 6Z"
        fill={fill}
        stroke={stroke}
        strokeWidth={sw}
        strokeLinejoin="round"
        strokeDasharray={variant === "missed" ? "4 3" : undefined}
      />
    </svg>
  );
}

interface StoryQuizProps {
  definition: StoryQuizDefinition;
  learnerKey?: string;
  initialMuted?: boolean;
  onMutedChange?: (muted: boolean) => void;
  onBackToLesson: () => void;
  onReplayPoem: () => void;
  panelRef: React.RefObject<HTMLDivElement | null>;
}

export default function StoryQuiz({
  definition,
  learnerKey = "guest",
  initialMuted = false,
  onMutedChange,
  onBackToLesson,
  onReplayPoem,
  panelRef,
}: StoryQuizProps) {
  const validationError = useMemo(() => validateStoryQuiz(definition), [definition]);
  const isEn = definition.locale === "en";
  const practiceMode = definition.scoringMode === "practice";
  const isPoem = definition.subjectId === "marathi" || definition.subjectId === "english";
  const backText =
    definition.backLabel || (isEn ? (isPoem ? "Back to poem" : "Back to lesson") : "कवितेकडे परत");
  const replayText =
    definition.replayLabel || (isEn ? (isPoem ? "Replay poem" : "Replay lesson") : "कविता पुन्हा पाहा");
  const letters = isEn ? OPTION_LETTERS_EN : OPTION_LETTERS;
  const fmtNum = (n: number) => (isEn ? String(Math.max(0, Math.trunc(n))) : toMarathiNum(n));
  const fmtStars = (n: number) => {
    if (!isEn) return formatMarathiStars(n);
    const safe = Math.max(0, Math.trunc(n));
    return safe === 1 ? `${safe} star` : `${safe} stars`;
  };
  const storageKey = `vv_story_quiz_${learnerKey}_${definition.chapterId}_${definition.version}`;
  const total = definition.questions.length;

  const [state, dispatch] = useReducer(quizReducer, undefined, () => {
    if (typeof window === "undefined") return initialState(null, total);
    try {
      const raw = window.localStorage.getItem(storageKey);
      if (raw) {
        return initialState(JSON.parse(raw) as Partial<QuizState>, total);
      }
    } catch {}
    return initialState(null, total);
  });

  const [muted, setMuted] = useState(initialMuted);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [transitioning, setTransitioning] = useState(false);
  const [glowSlot, setGlowSlot] = useState<number | null>(null);
  const [speakingQ, setSpeakingQ] = useState(false);
  const [speechAvailable, setSpeechAvailable] = useState(true);
  const [speechNotice, setSpeechNotice] = useState("");
  const [bgFailed, setBgFailed] = useState<Record<string, boolean>>({});
  const [reducedMotion, setReducedMotion] = useState(false);

  const stageRef = useRef<HTMLDivElement>(null);
  const fxRef = useRef<HTMLDivElement>(null);
  const promptRef = useRef<HTMLHeadingElement>(null);
  const slotRefs = useRef<Array<HTMLSpanElement | null>>([]);
  const optRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const checkBtnRef = useRef<HTMLButtonElement | null>(null);
  const ttsAbortRef = useRef<AbortController | null>(null);
  const ttsAudioRef = useRef<HTMLAudioElement | null>(null);
  const ttsUrlRef = useRef<string | null>(null);
  const timersRef = useRef<number[]>([]);
  const animationsRef = useRef<Animation[]>([]);

  const cancelEffects = useCallback(() => {
    animationsRef.current.forEach((a) => {
      try {
        a.cancel();
      } catch {}
    });
    animationsRef.current = [];
    if (fxRef.current) fxRef.current.innerHTML = "";
    timersRef.current.forEach((t) => window.clearTimeout(t));
    timersRef.current = [];
  }, []);

  const stopSpeech = useCallback(() => {
    if (ttsAbortRef.current) {
      ttsAbortRef.current.abort();
      ttsAbortRef.current = null;
    }
    if (ttsAudioRef.current) {
      try {
        ttsAudioRef.current.pause();
        ttsAudioRef.current.src = "";
      } catch {}
      ttsAudioRef.current = null;
    }
    if (ttsUrlRef.current) {
      URL.revokeObjectURL(ttsUrlRef.current);
      ttsUrlRef.current = null;
    }
    setSpeakingQ(false);
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setReducedMotion(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    const onFs = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
      cancelEffects();
    };
    const onResize = () => cancelEffects();
    document.addEventListener("fullscreenchange", onFs);
    window.addEventListener("resize", onResize);
    return () => {
      mq.removeEventListener("change", sync);
      document.removeEventListener("fullscreenchange", onFs);
      window.removeEventListener("resize", onResize);
      cancelEffects();
      stopSpeech();
    };
  }, [cancelEffects, stopSpeech]);

  // Preload existing quiz backgrounds
  useEffect(() => {
    [definition.assets.storybook, definition.assets.valley, definition.assets.celebration].forEach((src) => {
      const img = new window.Image();
      img.src = src;
    });
  }, [definition.assets]);

  // Persist attempt (never mutating on review)
  useEffect(() => {
    if (typeof window === "undefined" || state.phase === "review") return;
    try {
      window.localStorage.setItem(
        storageKey,
        JSON.stringify({
          currentIndex: state.currentIndex,
          records: state.records,
          started: state.started,
          completed: state.completed,
        })
      );
    } catch {}
  }, [state.currentIndex, state.records, state.started, state.completed, state.phase, storageKey]);

  useEffect(() => {
    if (state.phase === "asking" || state.phase === "review") {
      const t = window.setTimeout(() => promptRef.current?.focus(), 60);
      return () => window.clearTimeout(t);
    }
    return undefined;
  }, [state.phase, state.currentIndex, state.reviewIndex]);

  const earnedCount = useMemo(
    () =>
      definition.questions.reduce(
        (acc, q) => acc + (state.records[q.id]?.earnedStar ? 1 : 0),
        0
      ),
    [definition.questions, state.records]
  );

  const hasResumableAttempt = useMemo(
    () =>
      state.started &&
      !state.completed &&
      Object.values(state.records).some((r) => r.attempts.length > 0),
    [state.started, state.completed, state.records]
  );

  const activeIdx = state.phase === "review" ? state.reviewIndex : state.currentIndex;
  const currentQ = definition.questions[activeIdx] || definition.questions[0];
  const currentRec = state.records[currentQ.id] || emptyRecord(currentQ);
  const currentDraft =
    !isStandardQuestion(currentQ)
      ? state.phase === "review"
        ? createSolvedDraft(currentQ)
        : currentRec.draft || createInitialDraft(currentQ)
      : {};

  const launchStarFlightAndConfetti = useCallback(
    (sourceEl: HTMLElement | null, targetIdx: number) => {
      if (reducedMotion || !stageRef.current || !fxRef.current) return;
      const slot = slotRefs.current[targetIdx];
      if (!slot) return;

      const stageRect = stageRef.current.getBoundingClientRect();
      const fromRect = sourceEl
        ? sourceEl.getBoundingClientRect()
        : { left: stageRect.left + stageRect.width / 2, top: stageRect.top + stageRect.height * 0.58, width: 0, height: 0 };
      const toRect = slot.getBoundingClientRect();

      const startX = fromRect.left + fromRect.width / 2 - stageRect.left;
      const startY = fromRect.top + fromRect.height / 2 - stageRect.top;
      const endX = toRect.left + toRect.width / 2 - stageRect.left;
      const endY = toRect.top + toRect.height / 2 - stageRect.top;
      const ctrlX = (startX + endX) / 2 + (startX < endX ? -40 : 40);
      const ctrlY = Math.min(startY, endY) - 65;

      const starEl = document.createElement("img");
      starEl.src = definition.assets.star;
      starEl.alt = "";
      starEl.style.cssText =
        "position:absolute;left:0;top:0;width:34px;height:34px;transform:translate(-50%,-50%);will-change:transform,opacity;";
      fxRef.current.appendChild(starEl);

      const frames: Keyframe[] = [];
      for (let s = 0; s <= 12; s++) {
        const t = s / 12;
        const inv = 1 - t;
        const x = inv * inv * startX + 2 * inv * t * ctrlX + t * t * endX;
        const y = inv * inv * startY + 2 * inv * t * ctrlY + t * t * endY;
        const sc = 1.25 - 0.35 * t + Math.sin(t * Math.PI) * 0.25;
        frames.push({
          transform: `translate(${x}px, ${y}px) translate(-50%, -50%) scale(${sc}) rotate(${t * 210}deg)`,
          opacity: t > 0.9 ? 1 - (t - 0.9) * 8 : 1,
        });
      }

      const anim = starEl.animate(frames, {
        duration: 510,
        easing: "cubic-bezier(.22,.8,.36,1)",
        fill: "forwards",
      });
      animationsRef.current.push(anim);
      anim.onfinish = () => {
        starEl.remove();
        setGlowSlot(targetIdx);
        const gt = window.setTimeout(() => setGlowSlot(null), 260);
        timersRef.current.push(gt);
      };

      // Subtle confetti near outer edges only (< 800 ms)
      const colors = ["#FFD16D", "#5668ED", "#038F99", "#23AE66", "#DB5C53"];
      for (let c = 0; c < 12; c++) {
        const piece = document.createElement("span");
        piece.className = "sq-confetti";
        const onLeft = c % 2 === 0;
        const px = onLeft ? 32 + Math.random() * 96 : stageRect.width - 32 - Math.random() * 96;
        const py = stageRect.height * 0.56;
        piece.style.left = `${px}px`;
        piece.style.top = `${py}px`;
        piece.style.background = colors[c % colors.length];
        fxRef.current.appendChild(piece);
        const dx = (onLeft ? 1 : -1) * (18 + Math.random() * 52);
        const dy = -(55 + Math.random() * 78);
        const ca = piece.animate(
          [
            { transform: "translate(0,0) rotate(0deg)", opacity: 0.95 },
            { transform: `translate(${dx}px, ${dy}px) rotate(${(c % 2 ? 1 : -1) * 180}deg)`, opacity: 0 },
          ],
          { duration: 640 + Math.random() * 120, easing: "cubic-bezier(.15,.7,.35,1)", fill: "forwards" }
        );
        animationsRef.current.push(ca);
        ca.onfinish = () => piece.remove();
      }
    },
    [definition.assets.star, reducedMotion]
  );

  const handleSelectOption = (idx: number) => {
    if (!isStandardQuestion(currentQ)) return;
    if (state.phase !== "asking" && state.phase !== "retry") return;
    if (currentRec.outcome !== "pending" || currentRec.attempts.includes(idx)) return;
    stopSpeech();
    setSpeechNotice("");

    const isFirstTry = currentRec.attempts.length === 0;
    const isCorrect = idx === currentQ.correctIndex;
    dispatch({ type: "SELECT", question: currentQ, index: idx, practiceMode });

    if (isCorrect) {
      playGentleChime(muted);
      if (isFirstTry || practiceMode) {
        launchStarFlightAndConfetti(optRefs.current[idx], state.currentIndex);
      }
    } else if (currentQ.type === "fill_blank") {
      const t = window.setTimeout(() => {
        dispatch({ type: "CLEAR_WRONG_BLANK", questionId: currentQ.id });
      }, 950);
      timersRef.current.push(t);
    }
  };

  const handleSubmitInteractive = () => {
    if (isStandardQuestion(currentQ)) return;
    if (state.phase !== "asking" && state.phase !== "retry") return;
    if (currentRec.outcome !== "pending") return;
    stopSpeech();
    setSpeechNotice("");

    const res = evaluateInteractive(currentQ, currentDraft);
    dispatch({ type: "SUBMIT_INTERACTIVE", question: currentQ, draft: currentDraft });
    if (res.ok) {
      playGentleChime(muted);
      launchStarFlightAndConfetti(checkBtnRef.current, state.currentIndex);
    }
  };

  const handleAdvance = () => {
    if (state.phase !== "resolved" || transitioning) return;
    stopSpeech();
    cancelEffects();
    setSpeechNotice("");
    if (reducedMotion) {
      dispatch({ type: "NEXT", total });
      return;
    }
    setTransitioning(true);
    const t = window.setTimeout(() => {
      dispatch({ type: "NEXT", total });
      setTransitioning(false);
    }, 125);
    timersRef.current.push(t);
  };

  const handleListenQuestion = async () => {
    if (speakingQ) {
      stopSpeech();
      return;
    }
    stopSpeech();
    setSpeechNotice("");
    const fullText = isStandardQuestion(currentQ)
      ? `${currentQ.prompt.replace("{{blank}}", isEn ? "blank" : "रिकामी जागा")}. ${currentQ.options
          .map((opt, idx) => `${letters[idx]}, ${opt}`)
          .join(". ")}`
      : buildSpeechSummary(currentQ as MathsQuizQuestion);

    const ac = new AbortController();
    ttsAbortRef.current = ac;
    setSpeakingQ(true);
    try {
      const playback = await fetchVakyamAudio({
        text: fullText,
        personaId: definition.personaId,
        language: isEn ? "en" : "mr",
        signal: ac.signal,
      });
      if (ac.signal.aborted) {
        playback.dispose();
        return;
      }
      ttsAudioRef.current = playback.audio;
      ttsUrlRef.current = playback.objectUrl;
      playback.audio.volume = muted ? 0 : 1;
      playback.audio.onended = () => stopSpeech();
      playback.audio.onerror = () => stopSpeech();
      await playback.audio.play();
    } catch {
      if (ac.signal.aborted) return;
      stopSpeech();
      setSpeechAvailable(false);
      setSpeechNotice(isEn ? "Audio is currently unavailable." : "आवाज सध्या उपलब्ध नाही.");
    } finally {
      if (ttsAbortRef.current === ac) ttsAbortRef.current = null;
    }
  };

  const toggleMute = () => {
    const next = !muted;
    setMuted(next);
    if (ttsAudioRef.current) ttsAudioRef.current.volume = next ? 0 : 1;
    onMutedChange?.(next);
  };

  const toggleFullscreen = () => {
    if (document.fullscreenElement) {
      void document.exitFullscreen().catch(() => {});
    } else {
      void panelRef.current?.requestFullscreen?.().catch(() => {});
    }
  };

  const renderPromptWithBlank = (q: StandardStoryQuizQuestion, rec: QuestionAttempt) => {
    if (q.type !== "fill_blank") return q.prompt;
    const [before, after] = q.prompt.split("{{blank}}");
    const filledWord = rec.filledIndex !== null ? q.options[rec.filledIndex] : null;
    const blankCls =
      rec.outcome === "first_try_correct" || rec.outcome === "retry_correct" || rec.outcome === "missed_twice"
        ? "sq-blank filled correct"
        : rec.filledIndex !== null
        ? "sq-blank filled wrong"
        : "sq-blank empty";
    return (
      <>
        {before}
        <span
          className={blankCls}
          aria-label={
            filledWord
              ? isEn
                ? `Selected word ${filledWord}`
                : `निवडलेला शब्द ${filledWord}`
              : isEn
              ? "Blank space"
              : "रिकामी जागा"
          }
        >
          {filledWord ? <span key={filledWord} className="sq-blank-word">{filledWord}</span> : null}
        </span>
        {after}
      </>
    );
  };

  const renderInteractiveByType = (q: MathsInteractiveQuestion, locked: boolean) => {
    const update = (nextDraft: InteractiveDraft) =>
      dispatch({ type: "UPDATE_DRAFT", questionId: q.id, draft: nextDraft });
    switch (q.type) {
      case "number_hunt":
        return <NumberHuntGame question={q} draft={currentDraft} disabled={locked} onChange={update} />;
      case "digit_builder":
        return <DigitBuilderGame question={q} draft={currentDraft} disabled={locked} onChange={update} />;
      case "place_value_pairs":
        return <PlaceValuePairsGame question={q} draft={currentDraft} disabled={locked} onChange={update} />;
      case "bicycle_shop":
        return <BicycleShopGame question={q} draft={currentDraft} disabled={locked} onChange={update} />;
      case "peak_challenge":
        return <PeakChallengeGame question={q} draft={currentDraft} disabled={locked} onChange={update} />;
      case "treasure_lock":
        return (
          <TreasureLockGame
            question={q}
            draft={currentDraft}
            disabled={locked}
            unlocked={state.phase === "resolved" || state.phase === "review"}
            onChange={update}
          />
        );
    }
  };

  // Existing quiz backgrounds kept completely unchanged across every state
  const bgUrl =
    state.phase === "invitation"
      ? definition.assets.storybook
      : state.phase === "results"
      ? definition.assets.celebration
      : definition.assets.valley;
  const bgClass =
    state.phase === "invitation"
      ? "sq-bg sq-bg-start"
      : state.phase === "results"
      ? "sq-bg sq-bg-results"
      : "sq-bg sq-bg-valley";
  const scrimClass =
    state.phase === "invitation"
      ? "sq-scrim-start"
      : state.phase === "results"
      ? "sq-scrim-results"
      : "sq-scrim-valley";

  const resultHeading = isEn
    ? earnedCount === total
      ? "Awesome!"
      : earnedCount >= Math.ceil(total * 0.7)
      ? "Great job!"
      : earnedCount > 0
      ? "Nice try!"
      : "Let’s play again!"
    : earnedCount === total
    ? "शाब्बास!"
    : earnedCount > 0
    ? "छान प्रयत्न!"
    : "पुन्हा खेळू या!";

  const isInteractive = !isStandardQuestion(currentQ);
  const isLocked = state.phase === "resolved" || state.phase === "review";

  if (validationError || state.lastError) {
    return (
      <div className="sq-shell" lang={isEn ? "en" : "mr"} data-testid="story-quiz-error">
        <div className="sq-stage">
          <div className="sq-error">
            <h2 className="sq-invite-title" style={{ fontSize: "clamp(26px, 3cqw, 40px)" }}>
              {isEn ? "Could not open the quiz." : "प्रश्न उघडता आले नाहीत."}
            </h2>
            <div className="sq-results-actions">
              <button type="button" className="sq-btn-gold" onClick={() => dispatch({ type: "SET_ERROR", value: false })}>
                {isEn ? "Try again" : "पुन्हा प्रयत्न करा"}
              </button>
              <button type="button" className="sq-btn-navy" onClick={onBackToLesson}>
                {backText}
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="sq-shell" lang={isEn ? "en" : "mr"} data-testid={`story-quiz-${state.phase}`}>
      <div className="sq-stage" ref={stageRef}>
        {!bgFailed[bgUrl] && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={bgUrl}
            alt=""
            aria-hidden="true"
            className={bgClass}
            onError={() => setBgFailed((prev) => ({ ...prev, [bgUrl]: true }))}
          />
        )}
        <div className={scrimClass} aria-hidden="true" />

        <div className="sq-content">
          {/* ── A. Invitation ────────────────────────────────────────────── */}
          {state.phase === "invitation" && (
            <div className="sq-invite">
              <div className="sq-invite-stars" aria-hidden="true">
                <span className="sq-invite-ray" />
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={definition.assets.star} alt="" className="sq-invite-star left" />
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={definition.assets.star} alt="" className="sq-invite-star center" />
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={definition.assets.star} alt="" className="sq-invite-star right" />
                <span className="sq-invite-ray right" />
              </div>
              <h2 className="sq-invite-title">{isEn ? "Let’s collect stars!" : "तारे गोळा करू या!"}</h2>
              <p className="sq-invite-sub">
                {isEn
                  ? practiceMode
                    ? `${fmtNum(total)} activities. Solve each one to earn a star!`
                    : `${fmtNum(total)} questions. Get it right on the first try to earn a star!`
                  : `${toMarathiNum(total)} प्रश्न. पहिल्याच प्रयत्नात बरोबर उत्तर दिले की एक तारा!`}
              </p>
              <button
                type="button"
                className="sq-btn-gold sq-btn-start"
                data-testid="sq-start-btn"
                onClick={() => {
                  stopSpeech();
                  dispatch({ type: hasResumableAttempt ? "RESUME" : "START" });
                }}
              >
                <Play size={26} fill="currentColor" aria-hidden="true" />
                <span>
                  {isEn
                    ? hasResumableAttempt
                      ? "Continue quiz"
                      : "Start quiz"
                    : hasResumableAttempt
                    ? "पुढे खेळा"
                    : "प्रश्नमंजुषा सुरू करा"}
                </span>
              </button>
            </div>
          )}

          {/* ── B & C. Shared Question & Review View ────────────────────── */}
          {(state.phase === "asking" ||
            state.phase === "retry" ||
            state.phase === "resolved" ||
            state.phase === "review") && (
            <div className="sq-question-wrap">
              <div className="sq-topbar">
                <div className="sq-pill-count" data-testid="sq-progress-pill">
                  {isEn
                    ? `Q ${fmtNum(activeIdx + 1)} / ${fmtNum(total)}`
                    : `प्रश्न ${toMarathiNum(activeIdx + 1)} / ${toMarathiNum(total)}`}
                </div>

                <ol
                  className="sq-trail"
                  aria-label={
                    isEn
                      ? `Earned ${fmtStars(earnedCount)} out of ${fmtNum(total)}`
                      : `एकूण ${toMarathiNum(total)} पैकी ${formatMarathiStars(earnedCount)} मिळवले`
                  }
                >
                  {definition.questions.map((q, idx) => {
                    const rec = state.records[q.id];
                    const earned = Boolean(rec?.earnedStar);
                    const completedMiss =
                      !practiceMode &&
                      rec &&
                      (rec.outcome === "retry_correct" || rec.outcome === "missed_twice");
                    const isCurrent = idx === activeIdx;
                    return (
                      <li key={q.id} className="sq-trail-item">
                        {idx > 0 && (
                          <span className={`sq-trail-link ${idx <= activeIdx ? "done" : ""}`} aria-hidden="true" />
                        )}
                        <span
                          ref={(el) => {
                            slotRefs.current[idx] = el;
                          }}
                          className={`sq-trail-slot ${glowSlot === idx ? "glow" : ""}`}
                          data-testid={`sq-star-slot-${idx}`}
                          data-state={earned ? "earned" : completedMiss ? "missed" : isCurrent ? "current" : "upcoming"}
                          title={isEn ? `Question ${fmtNum(idx + 1)}` : `प्रश्न ${toMarathiNum(idx + 1)}`}
                        >
                          {earned ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img src={definition.assets.star} alt={isEn ? "Star earned" : "तारा मिळाला"} />
                          ) : (
                            <StarOutlineSvg
                              variant={completedMiss ? "missed" : isCurrent ? "current" : "upcoming"}
                            />
                          )}
                        </span>
                      </li>
                    );
                  })}
                </ol>

                <div className="sq-pill-stars" data-testid="sq-stars-pill" aria-live="polite">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={definition.assets.star} alt="" aria-hidden="true" />
                  <span>{fmtStars(earnedCount)}</span>
                </div>
              </div>

              {isInteractive ? (
                <div className={`sq-interactive-body ${transitioning ? "exiting" : ""}`}>
                  <div className="sq-instruction">
                    <span className="sq-rays left" aria-hidden="true"><i /><i /></span>
                    <span>{state.phase === "review" ? "Review answers" : currentQ.label}</span>
                    <span className="sq-rays right" aria-hidden="true"><i /><i /></span>
                  </div>

                  <h2 ref={promptRef} tabIndex={-1} className="sq-prompt" data-testid="sq-prompt">
                    {currentQ.prompt}
                  </h2>

                  <div className="mq-play-area">{renderInteractiveByType(currentQ, isLocked)}</div>

                  <div className="mq-action-row" aria-live="polite">
                    {state.phase === "resolved" ? (
                      <div className="sq-feedback-pill correct" data-testid="sq-feedback">
                        <Check size={17} strokeWidth={3} aria-hidden="true" />
                        <span>Correct! You earned a star!</span>
                      </div>
                    ) : state.phase === "review" ? (
                      <div className="sq-feedback-pill correct" data-testid="sq-feedback">
                        <Check size={17} strokeWidth={3} aria-hidden="true" />
                        <span>
                          {currentRec.firstTryCorrect
                            ? "Solved on first try (1 star)"
                            : currentRec.earnedStar
                            ? "Solved (1 star)"
                            : "Solution shown"}
                        </span>
                      </div>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="mq-btn-reset"
                          data-testid="mq-reset-btn"
                          aria-label="Reset this question"
                          title="Reset"
                          onClick={() => dispatch({ type: "RESET_CURRENT", question: currentQ })}
                        >
                          <RotateCcw size={18} aria-hidden="true" />
                        </button>
                        <button
                          ref={checkBtnRef}
                          type="button"
                          className="mq-btn-check"
                          data-testid="mq-check-btn"
                          onClick={handleSubmitInteractive}
                        >
                          {currentQ.type === "treasure_lock" ? (
                            <LockOpen size={18} strokeWidth={2.5} aria-hidden="true" />
                          ) : (
                            <Check size={19} strokeWidth={3} aria-hidden="true" />
                          )}
                          <span>{currentQ.type === "treasure_lock" ? "Unlock" : "Check answer"}</span>
                        </button>
                      </>
                    )}
                  </div>
                </div>
              ) : (
                <div className={`sq-q-body ${transitioning ? "exiting" : "entering"}`}>
                  <div className="sq-instruction">
                    <span className="sq-rays left" aria-hidden="true"><i /><i /></span>
                    <span>
                      {state.phase === "review"
                        ? isEn
                          ? "Review answers"
                          : "उत्तरांचे पुनरावलोकन"
                        : currentQ.type === "fill_blank"
                        ? isEn
                          ? "Fill in the blank"
                          : "रिकामी जागा भरा"
                        : isEn
                        ? "Choose the correct answer"
                        : "योग्य पर्याय निवडा"}
                    </span>
                    <span className="sq-rays right" aria-hidden="true"><i /><i /></span>
                  </div>

                  <h2 ref={promptRef} tabIndex={-1} className="sq-prompt" data-testid="sq-prompt">
                    {renderPromptWithBlank(currentQ, currentRec)}
                  </h2>

                  <div className="sq-options" role="group" aria-label={isEn ? "Choose an option" : "पर्याय निवडा"}>
                    {currentQ.options.map((opt, idx) => {
                      const isCorrectOpt = idx === currentQ.correctIndex;
                      const wasTried = currentRec.attempts.includes(idx);
                      const isResolved = state.phase === "resolved" || state.phase === "review";
                      const disabled = isResolved || (state.phase === "retry" && wasTried);

                      let cls = `sq-opt sq-opt-${idx}`;
                      if (isResolved && isCorrectOpt) cls += " correct";
                      else if (state.phase === "retry" && wasTried) cls += " retry-wrong";
                      else if (isResolved && !isCorrectOpt) cls += wasTried ? " retry-wrong" : " muted";

                      return (
                        <button
                          key={`${currentQ.id}_${idx}`}
                          ref={(el) => {
                            optRefs.current[idx] = el;
                          }}
                          type="button"
                          disabled={disabled}
                          data-testid={`sq-opt-${idx}`}
                          className={cls}
                          onClick={() => handleSelectOption(idx)}
                        >
                          <span className="sq-opt-letter">{letters[idx]}</span>
                          <span className="sq-opt-text">{opt}</span>
                          {isResolved && isCorrectOpt && (
                            <span className="sq-opt-badge" aria-label={isEn ? "Correct answer" : "योग्य उत्तर"}>
                              <Check size={18} strokeWidth={3} />
                            </span>
                          )}
                          {wasTried && !isCorrectOpt && (
                            <span className="sq-opt-badge" aria-label={isEn ? "Tried" : "प्रयत्न केला"}>
                              <RotateCcw size={15} strokeWidth={2.5} />
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>

                  <div className="sq-feedback-slot" aria-live="polite">
                    {state.phase === "retry" && (
                      <div className="sq-feedback-pill retry" data-testid="sq-feedback">
                        <RotateCcw size={16} aria-hidden="true" />
                        <span>
                          {isEn ? `Try again! ${currentQ.hint}` : `पुन्हा प्रयत्न कर! ${currentQ.hint}`}
                        </span>
                      </div>
                    )}
                    {state.phase === "resolved" && currentRec.outcome === "first_try_correct" && (
                      <div className="sq-feedback-pill correct" data-testid="sq-feedback">
                        <Check size={17} strokeWidth={3} aria-hidden="true" />
                        <span>{isEn ? "Correct! You earned a star!" : "बरोबर! एक तारा मिळाला!"}</span>
                      </div>
                    )}
                    {state.phase === "resolved" && currentRec.outcome === "retry_correct" && (
                      <div className="sq-feedback-pill correct" data-testid="sq-feedback">
                        <Sparkles size={16} aria-hidden="true" />
                        <span>
                          {isEn
                            ? practiceMode
                              ? "Correct! You earned a star!"
                              : "Correct now! Great effort!"
                            : "आता बरोबर! छान प्रयत्न!"}
                        </span>
                      </div>
                    )}
                    {state.phase === "resolved" && currentRec.outcome === "missed_twice" && (
                      <div className="sq-feedback-pill reveal" data-testid="sq-feedback">
                        <span>
                          {isEn
                            ? `Correct answer: ${currentQ.options[currentQ.correctIndex]}`
                            : `योग्य उत्तर: ${currentQ.options[currentQ.correctIndex]}`}
                        </span>
                      </div>
                    )}
                    {state.phase === "review" && (
                      <div
                        className={`sq-feedback-pill ${currentRec.earnedStar ? "correct" : "reveal"}`}
                        data-testid="sq-feedback"
                      >
                        <span>
                          {currentRec.outcome === "first_try_correct"
                            ? isEn
                              ? "Right on the first try (1 star)"
                              : "पहिल्याच प्रयत्नात बरोबर (१ तारा)"
                            : currentRec.outcome === "retry_correct"
                            ? isEn
                              ? practiceMode
                                ? "Solved after retry (1 star)"
                                : "Right on the second try"
                              : "पुन्हा प्रयत्नाने बरोबर"
                            : isEn
                            ? `Correct answer: ${currentQ.options[currentQ.correctIndex]}`
                            : `योग्य उत्तर: ${currentQ.options[currentQ.correctIndex]}`}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ── Results Screen (clean, firework-free, reused) ────────────── */}
          {state.phase === "results" && (
            <div className="sq-results">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={definition.assets.trophy} alt={isEn ? "Trophy" : "चषक"} className="sq-trophy" />
              <h2 className="sq-results-heading" data-testid="sq-results-heading">
                {resultHeading}
              </h2>
              <p className="sq-results-score" data-testid="sq-results-score">
                {fmtNum(earnedCount)} / {fmtNum(total)}
              </p>
              <div className="sq-results-actions">
                <button
                  type="button"
                  className="sq-btn-navy"
                  data-testid="sq-review-btn"
                  onClick={() => dispatch({ type: "OPEN_REVIEW" })}
                >
                  <ListChecks size={20} aria-hidden="true" />
                  <span>{isEn ? "Review answers" : "उत्तरे पाहा"}</span>
                </button>
                <button
                  type="button"
                  className="sq-btn-gold"
                  data-testid="sq-replay-btn"
                  onClick={() => {
                    cancelEffects();
                    stopSpeech();
                    dispatch({ type: "REPLAY" });
                  }}
                >
                  <RotateCcw size={20} aria-hidden="true" />
                  <span>{isEn ? "Play again" : "पुन्हा खेळा"}</span>
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="sq-fx" ref={fxRef} aria-hidden="true" />
      </div>

      {/* ── Footer bar inside exact player container ──────────────────── */}
      <footer className="sq-footer">
        <div>
          {state.phase === "invitation" ? (
            <button
              type="button"
              className="sq-footer-btn"
              onClick={() => {
                cancelEffects();
                stopSpeech();
                onReplayPoem();
              }}
            >
              <RotateCcw size={17} aria-hidden="true" />
              <span>{replayText}</span>
            </button>
          ) : state.phase === "review" ? (
            <button
              type="button"
              className="sq-footer-btn"
              disabled={state.reviewIndex === 0}
              onClick={() => dispatch({ type: "REVIEW_PREV" })}
            >
              <ChevronLeft size={18} aria-hidden="true" />
              <span>{isEn ? "Previous" : "मागचा प्रश्न"}</span>
            </button>
          ) : (
            <button
              type="button"
              className="sq-footer-btn"
              data-testid="sq-back-lesson-btn"
              onClick={() => {
                cancelEffects();
                stopSpeech();
                onBackToLesson();
              }}
            >
              <BookOpen size={17} aria-hidden="true" />
              <span>{backText}</span>
            </button>
          )}
        </div>

        <div
          className={`sq-footer-center ${state.phase === "invitation" ? "done" : ""}`}
        >
          {state.phase === "invitation" && (
            <>
              <Check size={18} strokeWidth={3} aria-hidden="true" />
              <span>
                {isEn
                  ? `All ${fmtNum(definition.slideCount)} slides completed!`
                  : `सर्व ${toMarathiNum(definition.slideCount)} स्लाइड्स पूर्ण!`}
              </span>
            </>
          )}
          {(state.phase === "asking" || state.phase === "retry") && (
            <>
              <Lightbulb size={17} color="#FFD16D" aria-hidden="true" />
              <span data-testid="sq-footer-hint">
                {speechNotice ||
                  (isInteractive && currentRec.retryMessage
                    ? currentRec.retryMessage
                    : isInteractive
                    ? currentQ.actionHint
                    : currentQ.type === "fill_blank"
                    ? isEn
                      ? "Click the missing word."
                      : "योग्य शब्दावर क्लिक करा."
                    : isEn
                    ? "Choose the best answer."
                    : "योग्य उत्तर निवडा.")}
              </span>
            </>
          )}
          {(state.phase === "resolved" || state.phase === "review") && (
            <span>{currentQ.explanation}</span>
          )}
        </div>

        <div className="sq-footer-right">
          {state.phase === "invitation" || state.phase === "results" ? (
            <>
              <button
                type="button"
                className="sq-icon-btn"
                aria-label={
                  isEn
                    ? muted
                      ? "Unmute sound"
                      : "Mute sound"
                    : muted
                    ? "आवाज सुरू करा"
                    : "आवाज बंद करा"
                }
                aria-pressed={muted}
                onClick={toggleMute}
              >
                {muted ? <VolumeX size={19} /> : <Volume2 size={19} />}
              </button>
              <button
                type="button"
                className="sq-icon-btn"
                aria-label={
                  isEn
                    ? isFullscreen
                      ? "Exit fullscreen"
                      : "Fullscreen"
                    : isFullscreen
                    ? "पूर्ण स्क्रीन बंद करा"
                    : "पूर्ण स्क्रीन"
                }
                onClick={toggleFullscreen}
              >
                {isFullscreen ? <Minimize size={19} /> : <Maximize size={19} />}
              </button>
            </>
          ) : state.phase === "resolved" ? (
            <button
              type="button"
              className="sq-footer-gold"
              data-testid="sq-next-btn"
              onClick={handleAdvance}
            >
              <span>
                {state.currentIndex + 1 >= total
                  ? isEn
                    ? "See results"
                    : "निकाल पाहा"
                  : isEn
                  ? "Next question"
                  : "पुढचा प्रश्न"}
              </span>
              <ChevronRight size={18} aria-hidden="true" />
            </button>
          ) : state.phase === "review" ? (
            state.reviewIndex + 1 < total ? (
              <button
                type="button"
                className="sq-footer-gold"
                onClick={() => dispatch({ type: "REVIEW_NEXT", total })}
              >
                <span>{isEn ? "Next question" : "पुढचा प्रश्न"}</span>
                <ChevronRight size={18} aria-hidden="true" />
              </button>
            ) : (
              <button
                type="button"
                className="sq-footer-gold"
                onClick={() => dispatch({ type: "BACK_TO_RESULTS" })}
              >
                <span>{isEn ? "Back to results" : "निकालाकडे परत"}</span>
              </button>
            )
          ) : speechAvailable ? (
            <button
              type="button"
              className="sq-footer-btn"
              data-testid="sq-listen-btn"
              onClick={() => void handleListenQuestion()}
            >
              {speakingQ ? <Loader2 size={17} className="animate-spin" /> : <Volume2 size={17} />}
              <span>{isEn ? (speakingQ ? "Stop" : "Listen") : speakingQ ? "थांबवा" : "प्रश्न ऐका"}</span>
            </button>
          ) : null}
        </div>
      </footer>
    </div>
  );
}
