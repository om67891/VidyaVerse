"use client";

import React, { useRef, useState } from "react";
import { Eraser, PenLine } from "lucide-react";
import {
  formatIndianNumber,
  type InteractiveDraft,
  type PeakChallengeQuestion,
} from "@/data/mathsChapter01Quiz";

type Pt = [number, number];

function range(pts: Pt[], axis: 0 | 1): number {
  if (!pts.length) return 0;
  const vals = pts.map((p) => p[axis]);
  return Math.max(...vals) - Math.min(...vals);
}

function isFlatStroke(pts: Pt[]): boolean {
  const w = range(pts, 0);
  const h = range(pts, 1);
  return w > 24 && h < Math.max(18, w * 0.28);
}

/** Local client-side recogniser for <, >, and = matching the reference geometry. */
export function recogniseComparisonSign(paths: Pt[][]): "" | "<" | ">" | "=" {
  if (!paths.length) return "";
  if (
    paths.length === 2 &&
    paths.every(isFlatStroke) &&
    Math.abs(paths[0][0][1] - paths[1][0][1]) > 8
  ) {
    return "=";
  }
  const all = paths.flat().slice().sort((a, b) => a[1] - b[1]);
  const w = range(all, 0);
  const h = range(all, 1);
  if (h < 28 || w < 14) return "";
  const first = all[0];
  const last = all[all.length - 1];
  const mid = all.filter((t) => Math.abs(t[1] - (first[1] + h / 2)) < h * 0.28);
  if (!mid.length) return "";
  const x0 = (first[0] + last[0]) / 2;
  const meanX = mid.reduce((sum, p) => sum + p[0], 0) / mid.length;
  if (Math.abs(first[0] - last[0]) <= 0.7 * w && Math.abs(meanX - x0) > 0.25 * w) {
    return meanX < x0 ? "<" : ">";
  }
  return "";
}

function presetPaths(sign: "<" | ">" | "="): Pt[][] {
  if (sign === "=") {
    return [
      [
        [43, 63],
        [149, 63],
      ],
      [
        [43, 107],
        [149, 107],
      ],
    ];
  }
  return sign === "<"
    ? [
        [
          [143, 32],
          [49, 85],
          [143, 138],
        ],
      ]
    : [
        [
          [49, 32],
          [143, 85],
          [49, 138],
        ],
      ];
}

interface Props {
  question: PeakChallengeQuestion;
  draft: InteractiveDraft;
  disabled: boolean;
  onChange: (next: InteractiveDraft) => void;
}

export default function PeakChallengeGame({ question, draft, disabled, onChange }: Props) {
  const paths = draft.paths || [];
  const symbol = draft.symbol || "";
  const padRef = useRef<SVGSVGElement>(null);
  const strokeRef = useRef<{ pointerId: number; pts: Pt[]; basePaths: Pt[][] } | null>(null);
  const [liveStroke, setLiveStroke] = useState<Pt[] | null>(null);

  const toPadCoords = (e: React.PointerEvent<SVGSVGElement>): Pt => {
    const svg = padRef.current!;
    const r = svg.getBoundingClientRect();
    const x = Math.max(0, Math.min(192, ((e.clientX - r.left) / Math.max(r.width, 1)) * 192));
    const y = Math.max(0, Math.min(170, ((e.clientY - r.top) / Math.max(r.height, 1)) * 170));
    return [Math.round(x * 10) / 10, Math.round(y * 10) / 10];
  };

  const applySign = (sign: "<" | ">" | "=") => {
    if (disabled) return;
    onChange({ ...draft, paths: presetPaths(sign), symbol: sign });
  };

  const clearPad = () => {
    if (disabled) return;
    setLiveStroke(null);
    strokeRef.current = null;
    onChange({ ...draft, paths: [], symbol: "" });
  };

  const handlePointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    if (disabled || !e.isPrimary || e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    // Clear stale recognition immediately whenever drawing changes
    const basePaths = symbol || paths.length >= 2 ? [] : paths;
    const pt = toPadCoords(e);
    strokeRef.current = { pointerId: e.pointerId, pts: [pt], basePaths };
    setLiveStroke([pt]);
    onChange({ ...draft, paths: basePaths, symbol: "" });
  };

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const st = strokeRef.current;
    if (!st || e.pointerId !== st.pointerId) return;
    const pt = toPadCoords(e);
    st.pts.push(pt);
    setLiveStroke([...st.pts]);
  };

  const handlePointerUp = (e: React.PointerEvent<SVGSVGElement>) => {
    const st = strokeRef.current;
    if (!st || e.pointerId !== st.pointerId) return;
    strokeRef.current = null;
    setLiveStroke(null);
    const nextPaths = st.pts.length > 1 ? [...st.basePaths, st.pts] : st.basePaths;
    const recognised = recogniseComparisonSign(nextPaths);
    onChange({ ...draft, paths: nextPaths, symbol: recognised });
  };

  const allPaths = liveStroke ? [...paths, liveStroke] : paths;

  return (
    <div className="mq-peaks">
      <div className="mq-hill">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={question.left.sprite} alt={question.left.name} className="mq-hillart" draggable={false} />
        <div className="mq-hillname">{question.left.name}</div>
        <div className="mq-height">{formatIndianNumber(question.left.metres)} m</div>
      </div>

      <div className="mq-chalk-col">
        <div className="mq-chalk">
          <svg
            ref={padRef}
            className="mq-pad"
            data-testid="mq-draw-pad"
            viewBox="0 0 192 170"
            role="img"
            aria-label={symbol ? `Drawn sign: ${symbol}` : "Drawing box for less than, greater than, or equals sign"}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={() => {
              strokeRef.current = null;
              setLiveStroke(null);
            }}
          >
            {allPaths.map((pts, idx) => (
              <polyline
                key={`stroke_${idx}`}
                stroke="#ffdc66"
                strokeWidth="10"
                fill="none"
                strokeLinejoin="round"
                strokeLinecap="round"
                style={{ filter: "drop-shadow(0 0 6px rgba(255, 208, 84, 0.45))" }}
                points={pts.map((p) => p.join(",")).join(" ")}
              />
            ))}
          </svg>
          {!allPaths.length && (
            <span className="mq-placeholder" aria-hidden="true">
              <PenLine size={28} />
              <span>Draw here</span>
            </span>
          )}
          <input
            type="text"
            disabled={disabled}
            maxLength={1}
            autoComplete="off"
            data-testid="mq-sign-input"
            aria-label="Type <, > or = sign"
            className="mq-sign-input"
            onChange={(e) => {
              const v = e.target.value.trim();
              e.target.value = "";
              if (v === "<" || v === ">" || v === "=") applySign(v);
            }}
            onKeyDown={(e) => {
              if (e.key === "<" || e.key === ">" || e.key === "=") {
                e.preventDefault();
                applySign(e.key);
              }
            }}
          />
        </div>

        {!disabled && (
          <div className="mq-sign-tools">
            {(["<", ">", "="] as const).map((s) => (
              <button
                key={s}
                type="button"
                data-testid={`mq-sign-btn-${s === "<" ? "lt" : s === ">" ? "gt" : "eq"}`}
                className={`mq-sign-chip ${symbol === s ? "active" : ""}`}
                aria-label={s === "<" ? "Enter less than" : s === ">" ? "Enter greater than" : "Enter equal to"}
                aria-pressed={symbol === s}
                onClick={() => applySign(s)}
              >
                {s}
              </button>
            ))}
            <button
              type="button"
              className="mq-sign-chip clear"
              data-testid="mq-sign-clear"
              aria-label="Clear drawing"
              onClick={clearPad}
            >
              <Eraser size={15} aria-hidden="true" />
              <span>Clear</span>
            </button>
          </div>
        )}
      </div>

      <div className="mq-hill">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={question.right.sprite} alt={question.right.name} className="mq-hillart" draggable={false} />
        <div className="mq-hillname">{question.right.name}</div>
        <div className="mq-height">{formatIndianNumber(question.right.metres)} m</div>
      </div>
    </div>
  );
}
