"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Item = { scene?: string; stage: string; question: string; choices: string[]; page?: number };
type Grade = { correct: boolean; explanation: string; visited: string[] };
const button =
  "rounded-xl border border-[#E7DEC8] bg-[#FFFDF9] text-[#2A2118] px-3 py-2 hover:bg-[#FEF3C7] hover:border-[#D97706] disabled:opacity-60 transition-colors cursor-pointer";
const post = (body: unknown) => ({ method: "POST", body: JSON.stringify(body) });

export default function Revision({ chapterId, subjectId }: { chapterId: string; subjectId: string }) {
  const url = "/api/student/revision/" + encodeURIComponent(chapterId);
  const [terms, setTerms] = useState<Record<string, unknown>[]>([]);
  useEffect(() => {
    let active = true;
    api
      .getGlossary(subjectId, chapterId)
      .then((t) => {
        if (active) setTerms(t);
      })
      .catch(() => {
        if (active) setTerms([]);
      });
    return () => {
      active = false;
    };
  }, [subjectId, chapterId]);

  const [items, setItems] = useState<Item[]>([]);
  const [done, setDone] = useState<string[]>([]);
  const [misses, setMisses] = useState<string[]>([]);
  const [index, setIndex] = useState(0);
  const [grade, setGrade] = useState<Grade>();
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .request<{ items: Item[]; resume?: string; visited: string[] }>(url)
      .then((r) => {
        if (!active) return;
        setItems(r.items);
        setDone(r.visited);
        const resume = r.items.findIndex((i) => i.stage === r.resume);
        setIndex(resume >= 0 ? resume : Math.max(0, r.items.findIndex((i) => !r.visited.includes(i.stage))));
        if (!r.items.length) setNote("No practice questions available for these pages.");
      })
      .catch((e) => setNote(String(e)));
    return () => {
      active = false;
    };
  }, [url]);

  const item = items[index];
  async function answer(choice: string) {
    setBusy(true);
    try {
      const result = await api.request<Grade>(url, post({ stage: item.stage, choice }));
      if (!result.correct) setMisses((prev) => [...prev, choice]);
      setGrade(result);
      setDone(result.visited);
      setNote("");
    } catch (e) {
      setNote(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3 py-3 text-sm text-[#2A2118]">
      {item && (
        <>
          <p className="text-[#92400E] font-semibold">
            {done.length} of {items.length} solved · Question {index + 1}
            {item.page ? " · Page " + item.page : ""}
          </p>
          <progress className="w-full accent-[#B45309]" max={items.length} value={done.length} />
          <div className="flex flex-wrap gap-2" aria-label="Lesson steps">
            {items.map((step, n) => (
              <button
                key={step.stage}
                disabled={busy}
                aria-current={index === n ? "step" : undefined}
                onClick={() => {
                  setGrade(undefined);
                  setIndex(n);
                  setMisses([]);
                  setNote("");
                }}
                className={
                  "rounded-full px-3 py-1.5 text-xs font-bold cursor-pointer " +
                  (index === n
                    ? "bg-[#B45309] text-white"
                    : done.includes(step.stage)
                    ? "bg-[#ECFDF5] text-[#047857]"
                    : "bg-[#FFFDF9] border border-[#E7DEC8] text-[#5C4A33]")
                }
              >
                {done.includes(step.stage) ? "✓ " : ""}
                {n + 1}
              </button>
            ))}
          </div>
          {item.scene && (
            <blockquote className="border-l-4 border-[#B45309] bg-[#FFFDF9] rounded-r-xl p-3 leading-6">
              {item.scene}
            </blockquote>
          )}
          <p className="leading-7 font-medium">{item.question}</p>
          <div className="flex gap-2 flex-wrap">
            {item.choices.map((c) => (
              <button
                key={c}
                className={button}
                disabled={busy || grade?.correct || misses.includes(c)}
                onClick={() => answer(c)}
              >
                {c}
              </button>
            ))}
          </div>
          {grade && (
            <div className="space-y-2">
              <p role="status">
                <strong>{grade.correct ? "Correct. " : "Try again. "}</strong>
                {grade.explanation}
              </p>
              <button
                className={button}
                onClick={() => {
                  const next = items.findIndex((v, n) => n > index && !done.includes(v.stage));
                  const revisit = items.findIndex((v) => !done.includes(v.stage));
                  setIndex(next >= 0 ? next : revisit >= 0 ? revisit : (index + 1) % items.length);
                  setMisses([]);
                  setGrade(undefined);
                  setNote("");
                }}
              >
                {done.length === items.length ? "Review again" : "Next question"}
              </button>
            </div>
          )}
        </>
      )}
      <p aria-live="polite" className="text-xs text-[#6E5F4E]">{note}</p>
      {terms.length > 0 && (
        <details>
          <summary className="cursor-pointer font-bold text-[#5C4A33]">
            Key Terms · {terms.length}
          </summary>
          {terms.map((t) => (
            <details className="p-2 border-b border-[#EFE6D5]" key={String(t.term_id)}>
              <summary className="cursor-pointer font-semibold">{String(t.term)}</summary>
              <p className="text-[#5C4A33] mt-1">{String(t.definition)}</p>
            </details>
          ))}
        </details>
      )}
      {subjectId === "mathematics" && <Recall />}
    </div>
  );
}

function Recall() {
  const [pair, setPair] = useState([1, 1]);
  const [operation, setOperation] = useState("multiply");
  const [feedback, setFeedback] = useState("");
  const [answer, setAnswer] = useState("");
  const [a, b] = pair;
  function next() {
    setPair([1 + Math.floor(Math.random() * 12), [2, 4, 5, 10, 20][Math.floor(Math.random() * 5)]]);
    setAnswer("");
    setFeedback("");
  }
  return (
    <details
      onToggle={(e) => {
        if (e.currentTarget.open) next();
      }}
    >
      <summary className="font-bold cursor-pointer text-[#5C4A33]">Number practice</summary>
      <form
        className="flex flex-wrap gap-2 items-center py-2"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            const r = await api.request<Grade>("/api/student/recall", post({ a, b, operation, answer }));
            setFeedback((r.correct ? "Correct. " : "Try again. ") + r.explanation);
          } catch (err) {
            setFeedback(String(err));
          }
        }}
      >
        <select
          className={button}
          aria-label="Practice type"
          value={operation}
          onChange={(e) => {
            setOperation(e.target.value);
            next();
          }}
        >
          <option value="multiply">Tables</option>
          <option value="decimal">Decimals</option>
          <option value="percent">Percentages</option>
          <option value="compare">Compare with 1</option>
        </select>
        <strong>
          {a} {operation === "multiply" ? "×" : "/"} {b} {operation === "compare" ? "<, = or > 1?" : "="}
        </strong>
        <input
          required
          aria-label="Your answer"
          className="p-2 border border-[#DDD2BC] bg-[#FFFDF9] rounded-xl w-24"
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
        />
        <button className={button}>Check</button>
        <button type="button" className={button} onClick={next}>
          Another
        </button>
      </form>
      <p role="status">{feedback}</p>
    </details>
  );
}
