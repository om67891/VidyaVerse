"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { useFetch } from "./Learning";

type Item = {
  id: string;
  title: string;
  version: string;
  reviewed: boolean;
  scene_count?: number;
  art_ready?: number;
  audio_en_ready?: number;
  audio_hi_ready?: number;
  quiz_count?: number;
};
type Question = { prompt: string; options: string[]; explanation: string; correct_index: number };

export default function TestReview() {
  const [cid, select] = useState("");
  const [revision, refresh] = useState(0);
  const [error, fail] = useState("");
  const list = useFetch<Item[]>("/api/reader/review?v=" + revision);
  const preview = useFetch<{ questions: Question[]; objective: string; pages: string }>(cid ? "/api/reader/review/" + cid : "");
  const item = list.data?.find((x) => x.id === cid);

  return (
    <details className="vv-review rounded-xl p-4 border border-slate-600" style={{ color: "#e8eef7", backgroundColor: "#111e30" }}>
      <summary className="cursor-pointer font-semibold" style={{ color: "#fcd34d" }}>History · Review chapter tests</summary>
      <p className="py-3" style={{ color: "#dbe4f0" }}>
        Review all ten questions against the textbook before releasing the test to demo students. Approving questions does not auto-publish pending artwork or Hindi audio.
      </p>
      <select aria-label="Review chapter" className="rounded p-2 max-w-full" style={{ color: "#182030", backgroundColor: "#f3f6f9" }} value={cid} onChange={(e) => select(e.target.value)}>
        <option value="">Choose chapter</option>
        {list.data?.map((x) => (
          <option value={x.id} key={x.id}>
            {x.title} · {x.reviewed ? "Approved" : "Pending"} ({x.art_ready ?? 0}/{x.scene_count ?? "?"} art · {x.audio_en_ready ?? 0}/{x.scene_count ?? "?"} EN)
          </option>
        ))}
      </select>
      {item && (
        <div className="my-3 text-xs flex flex-wrap gap-3" style={{ color: "#cbd5e1" }}>
          <span style={{ color: "#cbd5e1" }}>Revision: <code style={{ color: "#fde68a" }}>{item.version}</code></span>
          <span style={{ color: "#cbd5e1" }}>Art: {item.art_ready ?? 0}/{item.scene_count ?? "?"} new 16:9</span>
          <span style={{ color: "#cbd5e1" }}>EN audio: {item.audio_en_ready ?? 0}/{item.scene_count ?? "?"}</span>
          <span style={{ color: "#cbd5e1" }}>HI audio: {item.audio_hi_ready ?? 0}/{item.scene_count ?? "?"} (pending)</span>
          <span style={{ color: "#cbd5e1" }}>Quiz bank: {item.quiz_count ?? 10} MCQs</span>
        </div>
      )}
      {preview.data && item && (
        <>
          <p className="py-2" style={{ color: "#e8eef7" }}>
            {preview.data.objective}{" "}
            <a className="underline" style={{ color: "#f4bc66" }} target="_blank" rel="noreferrer" href={"/api/reader/book/history/" + cid}>
              Book pp. {preview.data.pages}
            </a>
          </p>
          {preview.data.questions.map((q, i) => (
            <article key={q.prompt} className="border-t border-slate-600 py-3" style={{ color: "#f3ecd9" }}>
              <strong style={{ color: "#f8fafc" }}>
                {i + 1}. {q.prompt}
              </strong>
              <p style={{ color: "#dbe4f0" }}>{q.options.join(" · ")}</p>
              <p style={{ color: "#5eead4" }}>
                Key · {q.options[q.correct_index]} — {q.explanation}
              </p>
            </article>
          ))}
          <button
            className="rounded-lg font-semibold p-3"
            style={{ backgroundColor: "#fcd34d", color: "#0f172a" }}
            onClick={async () => {
              try {
                await api.request("/api/reader/review/" + cid + "/" + item.version + "?approved=" + !item.reviewed, {
                  method: "POST",
                });
                refresh((v) => v + 1);
                fail("");
              } catch (e) {
                fail(String(e));
              }
            }}
          >
            {item.reviewed ? "Revoke test approval" : "Approve all ten reviewed questions"}
          </button>
        </>
      )}
      <p role="status" style={{ color: "#fca5a5" }}>{error || preview.error || list.error}</p>
    </details>
  );
}
