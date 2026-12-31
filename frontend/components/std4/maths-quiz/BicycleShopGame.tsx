"use client";

import React, { useLayoutEffect, useRef, useState } from "react";
import {
  MATHS_SPRITES,
  formatIndianNumber,
  type BicycleShopQuestion,
  type InteractiveDraft,
} from "@/data/mathsChapter01Quiz";

const BIKE_COLORS: Record<string, string> = {
  blue: "blue",
  yellow: "purple",
  red: "rose",
  green: "teal",
};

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
  question: BicycleShopQuestion;
  draft: InteractiveDraft;
  disabled: boolean;
  onChange: (next: InteractiveDraft) => void;
}

export default function BicycleShopGame({ question, draft, disabled, onChange }: Props) {
  const order = draft.bikeOrder || question.bikes.map((_, i) => i);
  const cardRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const prevPositionsRef = useRef<Record<string, number>>({});
  const ghostRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<{
    pointerId: number;
    fromPos: number;
    startX: number;
    startY: number;
    moved: boolean;
    w: number;
    h: number;
  } | null>(null);
  const skipClickRef = useRef(false);
  const pickedPosRef = useRef<number | null>(null);
  const orderRef = useRef<number[]>(order);
  orderRef.current = order;

  const [pickedPos, setPickedPos] = useState<number | null>(null);
  const setPickedPosSync = (v: number | null) => {
    pickedPosRef.current = v;
    setPickedPos(v);
  };
  const [draggingPos, setDraggingPos] = useState<number | null>(null);
  const [hoverPos, setHoverPos] = useState<number | null>(null);

  const snapshotPositions = () => {
    const snap: Record<string, number> = {};
    question.bikes.forEach((b) => {
      const el = cardRefs.current[b.id];
      if (el) snap[b.id] = el.getBoundingClientRect().left;
    });
    prevPositionsRef.current = snap;
  };

  useLayoutEffect(() => {
    const prev = prevPositionsRef.current;
    if (!Object.keys(prev).length) return;
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!reduced) {
      question.bikes.forEach((b) => {
        const el = cardRefs.current[b.id];
        if (!el || prev[b.id] === undefined) return;
        const dx = prev[b.id] - el.getBoundingClientRect().left;
        if (Math.abs(dx) > 1) {
          el.animate([{ translate: `${dx}px 0` }, { translate: "0 0" }], {
            duration: 230,
            easing: "ease-out",
          });
        }
      });
    }
    prevPositionsRef.current = {};
  }, [order, question.bikes]);

  const cleanupDrag = () => {
    if (ghostRef.current) {
      ghostRef.current.remove();
      ghostRef.current = null;
    }
    dragRef.current = null;
    setDraggingPos(null);
    setHoverPos(null);
  };

  const handleTapSwap = (pos: number) => {
    if (disabled) return;
    const cur = pickedPosRef.current;
    if (cur === null) {
      setPickedPosSync(pos);
      return;
    }
    if (cur === pos) {
      setPickedPosSync(null);
      return;
    }
    snapshotPositions();
    const next = [...orderRef.current];
    [next[cur], next[pos]] = [next[pos], next[cur]];
    orderRef.current = next;
    setPickedPosSync(null);
    onChange({ ...draft, bikeOrder: next });
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLButtonElement>, fromPos: number) => {
    if (disabled || !e.isPrimary || e.button !== 0) return;
    skipClickRef.current = false;
    cleanupDrag();
    const rect = e.currentTarget.getBoundingClientRect();
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = {
      pointerId: e.pointerId,
      fromPos,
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
    if (!d.moved && Math.hypot(e.clientX - d.startX, e.clientY - d.startY) < 7) return;
    if (!d.moved) {
      d.moved = true;
      setDraggingPos(d.fromPos);
      setPickedPosSync(null);
      const srcEl = e.currentTarget;
      const clone = srcEl.cloneNode(true) as HTMLDivElement;
      clone.classList.remove("mq-picked");
      clone.classList.add("mq-flying");
      clone.style.width = `${d.w}px`;
      clone.style.height = `${d.h}px`;
      clone.setAttribute("aria-hidden", "true");
      document.body.appendChild(clone);
      ghostRef.current = clone;
    }
    if (ghostRef.current) {
      ghostRef.current.style.left = `${e.clientX - d.w / 2}px`;
      ghostRef.current.style.top = `${e.clientY - d.h / 2}px`;
    }
    const under = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-mq-bike-pos]") as HTMLElement | null;
    if (under) {
      const p = Number(under.dataset.mqBikePos);
      setHoverPos(p !== d.fromPos ? p : null);
    } else {
      setHoverPos(null);
    }
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLButtonElement>) => {
    const d = dragRef.current;
    if (!d || e.pointerId !== d.pointerId) return;
    const moved = d.moved;
    const fromPos = d.fromPos;
    const under = document.elementFromPoint(e.clientX, e.clientY)?.closest("[data-mq-bike-pos]") as HTMLElement | null;
    cleanupDrag();
    if (!moved) return;
    skipClickRef.current = true;
    if (!under) return;
    const toPos = Number(under.dataset.mqBikePos);
    if (toPos === fromPos) return;
    snapshotPositions();
    const next = [...order];
    const [item] = next.splice(fromPos, 1);
    next.splice(toPos, 0, item);
    onChange({ ...draft, bikeOrder: next });
  };

  return (
    <div className="mq-shop">
      <div className="mq-bikerow" role="list" aria-label="Bicycles to sort by price">
        {order.map((bikeIdx, pos) => {
          const bike = question.bikes[bikeIdx];
          const color = BIKE_COLORS[bike.id] || "blue";
          const sprite = MATHS_SPRITES.bicycles[bike.id];
          return (
            <button
              key={bike.id}
              ref={(el) => {
                cardRefs.current[bike.id] = el;
              }}
              type="button"
              role="listitem"
              disabled={disabled}
              data-mq-bike-pos={pos}
              data-bike-id={bike.id}
              data-testid={`mq-bike-${bike.id}`}
              className={`mq-bike mq-raised mq-${color} ${pickedPos === pos ? "mq-picked" : ""} ${draggingPos === pos ? "mq-dragsrc" : ""} ${hoverPos === pos ? "mq-dragto" : ""}`}
              aria-label={`${bike.label}, ₹${formatIndianNumber(bike.price)}, position ${pos + 1}`}
              onPointerDown={(e) => handlePointerDown(e, pos)}
              onPointerMove={handlePointerMove}
              onPointerUp={handlePointerUp}
              onPointerCancel={cleanupDrag}
              onClick={() => {
                if (skipClickRef.current) {
                  skipClickRef.current = false;
                  return;
                }
                handleTapSwap(pos);
              }}
            >
              <span className="mq-bikeart">
                <GripDots />
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={sprite} alt="" aria-hidden="true" draggable={false} />
              </span>
              <span className="mq-cost">
                <em>₹</em>
                {formatIndianNumber(bike.price)}
              </span>
            </button>
          );
        })}
      </div>

      <div className="mq-track" aria-hidden="true">
        <span>{question.direction === "descending" ? "Highest price" : "Lowest price"}</span>
        <s />
        <span>{question.direction === "descending" ? "Lowest price" : "Highest price"}</span>
      </div>
    </div>
  );
}
