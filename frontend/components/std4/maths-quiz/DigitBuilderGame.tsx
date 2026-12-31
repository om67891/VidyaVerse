"use client";

import React, { useRef, useState } from "react";
import { Check } from "lucide-react";
import {
  DIAL_COLORS,
  PLACE_LABELS,
  type DigitBuilderQuestion,
  type InteractiveDraft,
} from "@/data/mathsChapter01Quiz";

function GripDots() {
  return (
    <svg className="mq-grip" width="12" height="20" viewBox="0 0 14 23" fill="currentColor" aria-hidden="true">
      {[4, 11.5, 19].map((y) => (
        <React.Fragment key={y}>
          <circle cx="3" cy={y} r="2.2" />
          <circle cx="11" cy={y} r="2.2" />
        </React.Fragment>
      ))}
    </svg>
  );
}

interface Props {
  question: DigitBuilderQuestion;
  draft: InteractiveDraft;
  disabled: boolean;
  onChange: (next: InteractiveDraft) => void;
}

export default function DigitBuilderGame({ question, draft, disabled, onChange }: Props) {
  const slots = draft.slots || question.digits.map(() => null);
  const rootRef = useRef<HTMLDivElement>(null);
  const ghostRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<{
    pointerId: number;
    cardIdx: number;
    startX: number;
    startY: number;
    moved: boolean;
    w: number;
    h: number;
  } | null>(null);
  const skipClickRef = useRef(false);
  const [draggingCard, setDraggingCard] = useState<number | null>(null);
  const [hoverSlot, setHoverSlot] = useState<number | "rack" | null>(null);

  const cleanupDrag = () => {
    if (ghostRef.current) {
      ghostRef.current.remove();
      ghostRef.current = null;
    }
    dragRef.current = null;
    setDraggingCard(null);
    setHoverSlot(null);
  };

  const moveCard = (cardIdx: number, targetSlot?: number) => {
    if (disabled) return;
    const next = [...slots];
    const fromSlot = next.indexOf(cardIdx);
    let dest = targetSlot;
    if (dest === undefined) {
      dest = fromSlot < 0 ? next.indexOf(null) : -1;
    }
    if (fromSlot === dest) return;
    if (fromSlot >= 0) {
      next[fromSlot] = dest >= 0 ? next[dest] : null;
    }
    if (dest >= 0) {
      next[dest] = cardIdx;
    }
    onChange({ ...draft, slots: next });
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLButtonElement>, cardIdx: number) => {
    if (disabled || !e.isPrimary || e.button !== 0) return;
    skipClickRef.current = false;
    cleanupDrag();
    const rect = e.currentTarget.getBoundingClientRect();
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = {
      pointerId: e.pointerId,
      cardIdx,
      startX: e.clientX,
      startY: e.clientY,
      moved: false,
      w: rect.width,
      h: rect.height,
    };
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    const d = dragRef.current;
    if (!d || e.pointerId !== d.pointerId) return;
    const dist = Math.hypot(e.clientX - d.startX, e.clientY - d.startY);
    if (dist < 7 && !d.moved) return;
    if (!d.moved) {
      d.moved = true;
      setDraggingCard(d.cardIdx);
      const ghost = document.createElement("div");
      ghost.className = `mq-token mq-raised mq-${DIAL_COLORS[d.cardIdx % 4]} mq-flying`;
      ghost.style.width = `${d.w}px`;
      ghost.style.height = `${d.h}px`;
      ghost.innerHTML = `<span>${question.digits[d.cardIdx]}</span>`;
      document.body.appendChild(ghost);
      ghostRef.current = ghost;
    }
    if (ghostRef.current) {
      ghostRef.current.style.left = `${e.clientX - d.w / 2}px`;
      ghostRef.current.style.top = `${e.clientY - d.h / 2}px`;
    }
    const under = document.elementFromPoint(e.clientX, e.clientY);
    const slotEl = under?.closest("[data-mq-slot]") as HTMLElement | null;
    if (slotEl) {
      setHoverSlot(Number(slotEl.dataset.mqSlot));
    } else if (under?.closest("[data-mq-rack]")) {
      setHoverSlot("rack");
    } else {
      setHoverSlot(null);
    }
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLButtonElement>) => {
    const d = dragRef.current;
    if (!d || e.pointerId !== d.pointerId) return;
    const moved = d.moved;
    const cardIdx = d.cardIdx;
    const under = document.elementFromPoint(e.clientX, e.clientY);
    cleanupDrag();
    if (!moved) return;
    skipClickRef.current = true;
    const slotEl = under?.closest("[data-mq-slot]") as HTMLElement | null;
    if (slotEl) {
      moveCard(cardIdx, Number(slotEl.dataset.mqSlot));
    } else if (under?.closest("[data-mq-rack]")) {
      moveCard(cardIdx, -1);
    }
  };

  const renderCard = (cardIdx: number, inSlot: number | null) => {
    const digit = question.digits[cardIdx];
    const color = DIAL_COLORS[cardIdx % 4];
    const slotLabel = inSlot !== null ? `, in ${PLACE_LABELS[inSlot]} place` : "";
    return (
      <button
        key={`card_${cardIdx}`}
        type="button"
        disabled={disabled}
        data-mq-slot={inSlot !== null ? inSlot : undefined}
        data-testid={inSlot !== null ? `mq-placed-${inSlot}` : `mq-card-${digit}`}
        className={`mq-token mq-raised mq-${color} ${inSlot !== null ? "mq-in-slot" : ""} ${draggingCard === cardIdx ? "mq-dragsrc" : ""} ${hoverSlot === inSlot && inSlot !== null ? "mq-dragto" : ""}`}
        aria-label={`Digit ${digit}${slotLabel}`}
        onPointerDown={(e) => handlePointerDown(e, cardIdx)}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={cleanupDrag}
        onClick={() => {
          if (skipClickRef.current) {
            skipClickRef.current = false;
            return;
          }
          moveCard(cardIdx);
        }}
      >
        <GripDots />
        <span>{digit}</span>
      </button>
    );
  };

  return (
    <div className="mq-builder" ref={rootRef}>
      <div className="mq-place-row">
        {PLACE_LABELS.map((place, slotIdx) => {
          const cardIdx = slots[slotIdx];
          return (
            <div className="mq-tower" key={place}>
              <span className="mq-place-label">{place}</span>
              {cardIdx !== null && cardIdx !== undefined ? (
                renderCard(cardIdx, slotIdx)
              ) : (
                <button
                  type="button"
                  disabled={disabled}
                  data-mq-slot={slotIdx}
                  data-testid={`mq-slot-empty-${slotIdx}`}
                  className={`mq-slot-open ${hoverSlot === slotIdx ? "mq-dragto" : ""}`}
                  aria-label={`Empty ${place} box`}
                  tabIndex={-1}
                />
              )}
            </div>
          );
        })}
      </div>

      <div
        className={`mq-rack ${hoverSlot === "rack" ? "mq-dragto-rack" : ""}`}
        data-mq-rack="1"
        aria-label="Digit cards rack"
      >
        {question.digits.map((digit, cardIdx) =>
          slots.includes(cardIdx) ? (
            <span className="mq-hole" key={`hole_${digit}`} aria-hidden="true">
              <Check size={24} strokeWidth={2.8} />
            </span>
          ) : (
            renderCard(cardIdx, null)
          )
        )}
      </div>
    </div>
  );
}
