"use client";

import React from "react";
import { Check } from "lucide-react";
import {
  formatIndianNumber,
  type InteractiveDraft,
  type NumberHuntQuestion,
} from "@/data/mathsChapter01Quiz";

function SparkleSvg() {
  return (
    <svg viewBox="-10 -10 20 20" width="20" height="20" fill="currentColor" aria-hidden="true">
      <path d="M0-11Q1-1 9 0Q1 1 0 11Q-1 1-9 0Q-1-1 0-11Z" />
    </svg>
  );
}

interface Props {
  question: NumberHuntQuestion;
  draft: InteractiveDraft;
  disabled: boolean;
  onChange: (next: InteractiveDraft) => void;
}

export default function NumberHuntGame({ question, draft, disabled, onChange }: Props) {
  const marked = draft.marked || [];

  const toggle = (idx: number) => {
    if (disabled) return;
    const nextMarked = marked.includes(idx)
      ? marked.filter((i) => i !== idx)
      : [...marked, idx];
    onChange({ ...draft, marked: nextMarked });
  };

  return (
    <div className="mq-numgrid" role="group" aria-label="Number tiles">
      {question.values.map((val, idx) => {
        const isCircled = marked.includes(idx);
        return (
          <button
            key={`${question.id}_${val}`}
            type="button"
            disabled={disabled}
            data-testid={`mq-tile-${idx}`}
            data-value={val}
            className={`mq-num ${isCircled ? "circled" : ""}`}
            aria-pressed={isCircled}
            aria-label={`${formatIndianNumber(val)}${isCircled ? ", circled" : ""}`}
            onClick={() => toggle(idx)}
          >
            <span className="mq-num-val">{formatIndianNumber(val)}</span>
            {isCircled && (
              <>
                <svg className="mq-circle" viewBox="0 0 186 96" aria-hidden="true" preserveAspectRatio="none">
                  <path
                    d="M147 15 C101 -1 20 13 16 51 C12 93 158 98 170 51 C177 23 122 5 78 11"
                    stroke="#ffdd5e"
                    strokeWidth="5"
                    fill="none"
                    strokeLinecap="round"
                  />
                </svg>
                <span className="mq-tw" aria-hidden="true"><SparkleSvg /></span>
                <span className="mq-tw small" aria-hidden="true"><SparkleSvg /></span>
                <span className="mq-tile-check" aria-hidden="true">
                  <Check size={14} strokeWidth={3} />
                </span>
              </>
            )}
          </button>
        );
      })}
    </div>
  );
}
