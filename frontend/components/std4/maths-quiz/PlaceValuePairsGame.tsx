"use client";

import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Undo2 } from "lucide-react";
import {
  DIAL_COLORS,
  formatIndianNumber,
  type InteractiveDraft,
  type PlaceValuePairsQuestion,
} from "@/data/mathsChapter01Quiz";

interface Props {
  question: PlaceValuePairsQuestion;
  draft: InteractiveDraft;
  disabled: boolean;
  onChange: (next: InteractiveDraft) => void;
}

type LineCoords = { x1: number; y1: number; x2: number; y2: number };

export default function PlaceValuePairsGame({ question, draft, disabled, onChange }: Props) {
  const pairs = draft.pairs || question.digits.map(() => null);
  const history = draft.pairHistory || [];
  const boardRef = useRef<HTMLDivElement>(null);
  const leftRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const rightRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const dragRef = useRef<{ pointerId: number; endpoint: number; moved: boolean } | null>(null);
  const pickedRef = useRef<number | null>(null);
  const pairsRef = useRef<Array<number | null>>(pairs);
  const skipClickRef = useRef(false);

  const [picked, setPicked] = useState<number | null>(null);
  pairsRef.current = pairs;
  const setPickedSync = (val: number | null) => {
    pickedRef.current = val;
    setPicked(val);
  };
  const [hoverTarget, setHoverTarget] = useState<number | null>(null);
  const [previewPath, setPreviewPath] = useState<string>("");
  const [svgSize, setSvgSize] = useState({ w: 600, h: 260 });
  const [coords, setCoords] = useState<Array<LineCoords | null>>([null, null, null, null]);

  const recompute = useCallback(() => {
    const board = boardRef.current;
    if (!board) return;
    const br = board.getBoundingClientRect();
    if (br.width === 0 || br.height === 0) return;
    setSvgSize({ w: br.width, h: br.height });

    const next: Array<LineCoords | null> = question.digits.map((_, leftIdx) => {
      const rightIdx = pairs[leftIdx];
      if (rightIdx === null || rightIdx === undefined) return null;
      const lBtn = leftRefs.current[leftIdx];
      const rBtn = rightRefs.current[rightIdx];
      if (!lBtn || !rBtn) return null;
      const lr = lBtn.getBoundingClientRect();
      const rr = rBtn.getBoundingClientRect();
      return {
        x1: lr.right - br.left,
        y1: lr.top + lr.height / 2 - br.top,
        x2: rr.left - br.left,
        y2: rr.top + rr.height / 2 - br.top,
      };
    });
    setCoords(next);
  }, [pairs, question.digits]);

  useLayoutEffect(() => {
    recompute();
  }, [recompute]);

  useEffect(() => {
    const board = boardRef.current;
    if (!board || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => recompute());
    ro.observe(board);
    window.addEventListener("resize", recompute);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", recompute);
    };
  }, [recompute]);

  const commitPairs = (nextPairs: Array<number | null>) => {
    const prevSnapshot = [...pairsRef.current];
    pairsRef.current = nextPairs;
    onChange({
      ...draft,
      pairs: nextPairs,
      pairHistory: [...history.slice(-12), prevSnapshot],
    });
  };

  const connect = (a: number, b: number) => {
    if (disabled) return;
    const left = Math.min(a, b);
    const right = Math.max(a, b) - 4;
    if (left >= 4 || right < 0 || right >= 4) return;
    const next = [...pairsRef.current];
    const prevOwner = next.indexOf(right);
    if (prevOwner >= 0) next[prevOwner] = null;
    next[left] = right;
    setPickedSync(null);
    commitPairs(next);
  };

  const handleTap = (endpoint: number) => {
    if (disabled) return;
    const curPicked = pickedRef.current;
    if (curPicked !== null && (curPicked < 4) !== (endpoint < 4)) {
      connect(curPicked, endpoint);
      return;
    }
    if (curPicked === endpoint) {
      const leftIdx = endpoint < 4 ? endpoint : pairsRef.current.indexOf(endpoint - 4);
      if (leftIdx >= 0 && pairsRef.current[leftIdx] !== null) {
        const next = [...pairsRef.current];
        next[leftIdx] = null;
        commitPairs(next);
      }
      setPickedSync(null);
      return;
    }
    setPickedSync(endpoint);
  };

  const handleUndo = () => {
    if (disabled || history.length === 0) return;
    const prev = history[history.length - 1];
    setPickedSync(null);
    pairsRef.current = prev;
    onChange({ ...draft, pairs: prev, pairHistory: history.slice(0, -1) });
  };

  const endpointCenter = (endpoint: number) => {
    const board = boardRef.current;
    const el = endpoint < 4 ? leftRefs.current[endpoint] : rightRefs.current[endpoint - 4];
    if (!board || !el) return null;
    const br = board.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    return {
      x: endpoint < 4 ? r.right - br.left : r.left - br.left,
      y: r.top + r.height / 2 - br.top,
    };
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLButtonElement>, endpoint: number) => {
    if (disabled || !e.isPrimary || e.button !== 0) return;
    skipClickRef.current = false;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = { pointerId: e.pointerId, endpoint, moved: false };
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    const d = dragRef.current;
    if (!d || e.pointerId !== d.pointerId) return;
    const board = boardRef.current;
    const start = endpointCenter(d.endpoint);
    if (!board || !start) return;
    const br = board.getBoundingClientRect();
    const x = e.clientX - br.left;
    const y = e.clientY - br.top;
    if (!d.moved && Math.hypot(x - start.x, y - start.y) < 8) return;
    d.moved = true;
    const dx = (x - start.x) * 0.45;
    setPreviewPath(`M${start.x} ${start.y} C${start.x + dx} ${start.y} ${x - dx} ${y} ${x} ${y}`);

    const under = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-mq-plug]") as HTMLElement | null;
    if (under) {
      const targetId = Number(under.dataset.mqPlug);
      if ((targetId < 4) !== (d.endpoint < 4)) setHoverTarget(targetId);
      else setHoverTarget(null);
    } else {
      setHoverTarget(null);
    }
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLButtonElement>) => {
    const d = dragRef.current;
    if (!d || e.pointerId !== d.pointerId) return;
    const moved = d.moved;
    const from = d.endpoint;
    dragRef.current = null;
    setPreviewPath("");
    setHoverTarget(null);
    if (!moved) return;
    skipClickRef.current = true;
    const under = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-mq-plug]") as HTMLElement | null;
    if (under) {
      const to = Number(under.dataset.mqPlug);
      if ((to < 4) !== (from < 4)) connect(from, to);
    }
  };

  const hasAnyConnection = pairs.some((v) => v !== null);

  return (
    <div className="mq-match-wrap">
      <div className="mq-match" ref={boardRef}>
        <svg className="mq-wires" width={svgSize.w} height={svgSize.h} aria-hidden="true">
          {coords.map((ln, leftIdx) => {
            if (!ln) return null;
            const bend = Math.max(48, (ln.x2 - ln.x1) * 0.42);
            return (
              <path
                key={`wire_${leftIdx}`}
                d={`M${ln.x1} ${ln.y1} C${ln.x1 + bend} ${ln.y1} ${ln.x2 - bend} ${ln.y2} ${ln.x2} ${ln.y2}`}
                className={`mq-wire mq-${DIAL_COLORS[leftIdx]}`}
              />
            );
          })}
          {previewPath && <path d={previewPath} className="mq-wire mq-lead" />}
        </svg>

        <div className="mq-col" role="group" aria-label="Digits">
          {question.digits.map((digit, leftIdx) => {
            const pairedRight = pairs[leftIdx];
            const isOn = pairedRight !== null && pairedRight !== undefined;
            const endpoint = leftIdx;
            const color = DIAL_COLORS[leftIdx];
            return (
              <button
                key={`l_${leftIdx}`}
                ref={(el) => {
                  leftRefs.current[leftIdx] = el;
                }}
                type="button"
                disabled={disabled}
                data-mq-plug={endpoint}
                data-testid={`mq-left-${digit}`}
                className={`mq-plug mq-raised mq-${color} ${isOn ? "on" : ""} ${picked === endpoint ? "mq-picked" : ""} ${hoverTarget === endpoint ? "mq-dragto" : ""}`}
                aria-label={`Digit ${digit}${isOn ? `, matched to ${formatIndianNumber(question.values[pairedRight!])}` : ""}`}
                onPointerDown={(e) => handlePointerDown(e, endpoint)}
                onPointerMove={handlePointerMove}
                onPointerUp={handlePointerUp}
                onPointerCancel={() => {
                  dragRef.current = null;
                  setPreviewPath("");
                  setHoverTarget(null);
                }}
                onClick={() => {
                  if (skipClickRef.current) {
                    skipClickRef.current = false;
                    return;
                  }
                  handleTap(endpoint);
                }}
              >
                <span>{digit}</span>
                <i aria-hidden="true" />
              </button>
            );
          })}
        </div>

        <div className="mq-col" role="group" aria-label="Place values">
          {question.values.map((val, rightIdx) => {
            const ownerLeft = pairs.indexOf(rightIdx);
            const isOn = ownerLeft >= 0;
            const endpoint = 4 + rightIdx;
            const color = isOn ? DIAL_COLORS[ownerLeft] : "blue";
            return (
              <button
                key={`r_${val}`}
                ref={(el) => {
                  rightRefs.current[rightIdx] = el;
                }}
                type="button"
                disabled={disabled}
                data-mq-plug={endpoint}
                data-testid={`mq-right-${val}`}
                className={`mq-plug mq-right mq-raised mq-${color} ${isOn ? "on" : "dim"} ${picked === endpoint ? "mq-picked" : ""} ${hoverTarget === endpoint ? "mq-dragto" : ""}`}
                aria-label={`Value ${formatIndianNumber(val)}${isOn ? `, matched to digit ${question.digits[ownerLeft]}` : ""}`}
                onPointerDown={(e) => handlePointerDown(e, endpoint)}
                onPointerMove={handlePointerMove}
                onPointerUp={handlePointerUp}
                onPointerCancel={() => {
                  dragRef.current = null;
                  setPreviewPath("");
                  setHoverTarget(null);
                }}
                onClick={() => {
                  if (skipClickRef.current) {
                    skipClickRef.current = false;
                    return;
                  }
                  handleTap(endpoint);
                }}
              >
                <i aria-hidden="true" />
                <span>{formatIndianNumber(val)}</span>
              </button>
            );
          })}
        </div>
      </div>

      {!disabled && (history.length > 0 || hasAnyConnection) && (
        <button
          type="button"
          className="mq-inline-util mq-pair-undo-side"
          data-testid="mq-pair-undo"
          onClick={handleUndo}
          disabled={history.length === 0}
        >
          <Undo2 size={14} aria-hidden="true" />
          <span>Undo</span>
        </button>
      )}
    </div>
  );
}
