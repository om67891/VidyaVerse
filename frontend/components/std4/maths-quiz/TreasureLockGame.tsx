"use client";

import React, { useRef, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import {
  DIAL_COLORS,
  MATHS_SPRITES,
  PLACE_LABELS,
  type InteractiveDraft,
  type TreasureLockQuestion,
} from "@/data/mathsChapter01Quiz";

interface Props {
  question: TreasureLockQuestion;
  draft: InteractiveDraft;
  disabled: boolean;
  unlocked: boolean;
  onChange: (next: InteractiveDraft) => void;
}

export default function TreasureLockGame({ question, draft, disabled, unlocked, onChange }: Props) {
  const code = draft.code || question.initialDigits;
  const swipeRef = useRef<{ pointerId: number; dialIdx: number; startY: number } | null>(null);
  const [pulseKey, setPulseKey] = useState<[number, number, number, number]>([0, 0, 0, 0]);

  const stepDial = (dialIdx: number, delta: number) => {
    if (disabled) return;
    const next = [...code] as [number, number, number, number];
    next[dialIdx] = (next[dialIdx] + delta + 1000) % 10;
    const nextPulse = [...pulseKey] as [number, number, number, number];
    nextPulse[dialIdx] += 1;
    setPulseKey(nextPulse);
    onChange({ ...draft, code: next });
  };

  return (
    <div className="mq-combo">
      <div className="mq-dials" role="group" aria-label="Four-digit lock code">
        {code.map((digit, dialIdx) => (
          <div
            key={PLACE_LABELS[dialIdx]}
            className={`mq-dial mq-raised mq-${DIAL_COLORS[dialIdx]}`}
            data-dial={dialIdx}
            onKeyDown={(e) => {
              if (e.key === "ArrowUp") {
                e.preventDefault();
                stepDial(dialIdx, 1);
              } else if (e.key === "ArrowDown") {
                e.preventDefault();
                stepDial(dialIdx, -1);
              }
            }}
          >
            <button
              type="button"
              disabled={disabled}
              data-testid={`mq-dial-up-${dialIdx}`}
              aria-label={`Increase ${PLACE_LABELS[dialIdx]}`}
              onClick={() => stepDial(dialIdx, 1)}
            >
              <ChevronUp size={24} strokeWidth={3.2} aria-hidden="true" />
            </button>
            <b
              key={`${dialIdx}_${pulseKey[dialIdx]}`}
              className={pulseKey[dialIdx] > 0 ? "mq-rolling" : ""}
              tabIndex={disabled ? -1 : 0}
              data-testid={`mq-dial-val-${dialIdx}`}
              aria-label={`${PLACE_LABELS[dialIdx]} ${digit}`}
              onPointerDown={(e) => {
                if (disabled || !e.isPrimary) return;
                e.currentTarget.setPointerCapture(e.pointerId);
                swipeRef.current = { pointerId: e.pointerId, dialIdx, startY: e.clientY };
              }}
              onPointerUp={(e) => {
                const sw = swipeRef.current;
                if (!sw || e.pointerId !== sw.pointerId) return;
                swipeRef.current = null;
                const dy = sw.startY - e.clientY;
                if (Math.abs(dy) > 10) {
                  const steps = Math.sign(dy) * Math.min(9, Math.max(1, Math.round(Math.abs(dy) / 36)));
                  stepDial(sw.dialIdx, steps);
                }
              }}
              onPointerCancel={() => {
                swipeRef.current = null;
              }}
            >
              {digit}
            </b>
            <button
              type="button"
              disabled={disabled}
              data-testid={`mq-dial-down-${dialIdx}`}
              aria-label={`Decrease ${PLACE_LABELS[dialIdx]}`}
              onClick={() => stepDial(dialIdx, -1)}
            >
              <ChevronDown size={24} strokeWidth={3.2} aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>

      <div className={`mq-chest-wrap ${unlocked ? "won" : ""}`}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={unlocked ? MATHS_SPRITES.chests.open : MATHS_SPRITES.chests.closed}
          alt={unlocked ? "Opened treasure chest filled with golden stars" : "Locked treasure chest"}
          data-testid="mq-chest-img"
          draggable={false}
        />
      </div>
    </div>
  );
}
