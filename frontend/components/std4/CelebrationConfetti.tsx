"use client";

import React from "react";

const CONFETTI_PIECES = Array.from({ length: 42 }, (_, idx) => {
  const spreadX = ((idx % 14) - 6.5) * 42 + (idx % 3) * 8;
  const fallY = 220 + (idx % 5) * 55;
  const colors = [
    "#D97706", // Saffron marigold
    "#F59E0B", // Warm gold
    "#B45309", // Deep heritage amber
    "#059669", // Sage emerald
    "#E11D48", // Festive kumkum
    "#FDE68A", // Soft gold shimmer
  ];
  return {
    id: idx,
    left: `${8 + ((idx * 23) % 84)}%`,
    tx: `${spreadX}px`,
    ty: `${fallY}px`,
    rot: `${180 + (idx * 67) % 420}deg`,
    color: colors[idx % colors.length],
    delay: `${(idx % 8) * 0.09}s`,
    dur: `${2.1 + (idx % 4) * 0.35}s`,
    shape: idx % 3 === 0 ? "w-2.5 h-2.5 rounded-full" : idx % 3 === 1 ? "w-2 h-4 rounded-xs" : "w-3 h-2 rounded-xs",
  };
});

export default function CelebrationConfetti() {
  return (
    <div
      aria-hidden="true"
      data-testid="quiz-celebration-confetti"
      className="pointer-events-none absolute inset-x-0 top-0 h-full overflow-hidden z-20"
    >
      {CONFETTI_PIECES.map((p) => (
        <span
          key={p.id}
          className={`confetti-particle absolute top-2 ${p.shape}`}
          style={
            {
              left: p.left,
              backgroundColor: p.color,
              "--tx": p.tx,
              "--ty": p.ty,
              "--rot": p.rot,
              "--delay": p.delay,
              "--dur": p.dur,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}
