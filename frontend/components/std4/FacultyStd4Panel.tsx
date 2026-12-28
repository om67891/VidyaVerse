"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  Clock,
  Filter,
  MessageSquare,
  Search,
  Video,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";
import { api } from "@/lib/api";
import type { Std4FacultyProgressResponse } from "@/types/contracts";

function formatSecShort(sec: number): string {
  const s = Math.max(0, Math.round(sec));
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${m}m ${rem}s`;
}

export default function FacultyStd4Panel({ classroomId }: { classroomId: string }) {
  const [report, setReport] = useState<Std4FacultyProgressResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  // Filters
  const [studentFilter, setStudentFilter] = useState("");
  const [subjectFilter, setSubjectFilter] = useState("");
  const [chapterFilter, setChapterFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [expandedRowKey, setExpandedRowKey] = useState<string | null>(null);

  // Video Verification Manager
  const [videos, setVideos] = useState<Array<Record<string, unknown>>>([]);
  const [ytApiConfigured, setYtApiConfigured] = useState<boolean | null>(null);
  const [onlyUnresolved, setOnlyUnresolved] = useState(false);
  const [editChapter, setEditChapter] = useState<{ subject_id: string; chapter_id: string; title: string } | null>(null);
  const [vidInput, setVidInput] = useState("");
  const [fallbackInput, setFallbackInput] = useState("");
  const [mfkOverride, setMfkOverride] = useState<string>("");
  const [searchQueryInput, setSearchQueryInput] = useState("");
  const [notesInput, setNotesInput] = useState("");
  const [searchResults, setSearchResults] = useState<Array<Record<string, unknown>>>([]);
  const [searchingYt, setSearchingYt] = useState(false);
  const [savingVideo, setSavingVideo] = useState(false);
  const [videoNotice, setVideoNotice] = useState<string | null>(null);

  const loadVideos = useCallback(async () => {
    try {
      const res = await api.getFacultyStd4Videos(subjectFilter || undefined, onlyUnresolved);
      setVideos(res.videos || []);
      if (typeof res.api_configured === "boolean") {
        setYtApiConfigured(res.api_configured);
      }
    } catch {}
  }, [subjectFilter, onlyUnresolved]);

  useEffect(() => {
    let active = true;
    api
      .getFacultyStd4Progress({
        classroom_id: classroomId || undefined,
        student_id: studentFilter || undefined,
        subject_id: subjectFilter || undefined,
        chapter_id: chapterFilter || undefined,
        completion_status: statusFilter || undefined,
      })
      .then((res) => {
        if (active) {
          setReport(res);
          setErr(null);
          setLoading(false);
        }
      })
      .catch((e) => {
        if (active) {
          setErr(e instanceof Error ? e.message : "Failed to load Standard IV analytics.");
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [classroomId, studentFilter, subjectFilter, chapterFilter, statusFilter]);

  useEffect(() => {
    let active = true;
    api
      .getFacultyStd4Videos(subjectFilter || undefined, onlyUnresolved)
      .then((res) => {
        if (active) {
          setVideos(res.videos || []);
          if (typeof res.api_configured === "boolean") {
            setYtApiConfigured(res.api_configured);
          }
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [subjectFilter, onlyUnresolved]);

  const rows = report?.rows || [];
  const summaryTotals = report?.subject_question_totals || [];

  return (
    <div className="space-y-6" data-testid="faculty-std4-panel">
      {/* Student-by-Chapter Progress Matrix */}
      <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-indigo-600" />
              <span>Standard IV Student-by-Chapter Progress & Question Analytics</span>
            </h2>
            <p className="text-xs text-slate-500">
              Tracks slides viewed, active per-slide seconds, permitted video watch time, quiz scores, and chatbot question attribution without exposing private transcripts.
            </p>
          </div>
          <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200">
            {rows.length} rows
          </span>
        </div>

        {/* Filters */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 bg-slate-50 p-3 rounded-xl border border-slate-200 text-xs">
          <label className="space-y-1">
            <span className="font-bold text-slate-600 flex items-center gap-1">
              <Filter size={12} /> Student
            </span>
            <select
              aria-label="Filter by student"
              value={studentFilter}
              onChange={(e) => setStudentFilter(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
            >
              <option value="">All assigned students</option>
              {(report?.filters.students || []).map((st) => (
                <option key={st.student_id} value={st.student_id}>
                  {st.display_name} ({st.classroom_name})
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1">
            <span className="font-bold text-slate-600">Subject</span>
            <select
              aria-label="Filter by subject"
              value={subjectFilter}
              onChange={(e) => setSubjectFilter(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
            >
              <option value="">All 5 Std IV subjects</option>
              {(report?.filters.subjects || []).map((sub) => (
                <option key={sub.subject_id} value={sub.subject_id}>
                  {sub.name}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1">
            <span className="font-bold text-slate-600">Chapter ID</span>
            <input
              type="text"
              aria-label="Filter by chapter ID"
              placeholder="e.g. history_chapter_01"
              value={chapterFilter}
              onChange={(e) => setChapterFilter(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
            />
          </label>

          <label className="space-y-1">
            <span className="font-bold text-slate-600">Completion Status</span>
            <select
              aria-label="Filter by completion status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
            >
              <option value="">All statuses (including not started)</option>
              <option value="completed">Completed (100%)</option>
              <option value="quiz_ready">Quiz Ready (90%)</option>
              <option value="in_progress">In Progress</option>
              <option value="not_started">Not Started</option>
            </select>
          </label>
        </div>

        {/* Subject Question Attribution Totals (Whole-book unassigned shown separately) */}
        {summaryTotals.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            {summaryTotals.map((tot) => (
              <div
                key={`${tot.student_id}-${tot.subject_id}`}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs space-y-1"
              >
                <div className="flex items-center justify-between font-bold text-slate-900">
                  <span>{tot.student_name}</span>
                  <span className="uppercase text-[10px] px-2 py-0.5 rounded bg-white border border-slate-200">
                    {tot.subject_id}
                  </span>
                </div>
                <div className="flex items-center justify-between text-slate-700">
                  <span>Total questions sent:</span>
                  <strong>{tot.total_questions}</strong>
                </div>
                <div className="flex items-center justify-between text-slate-600">
                  <span>Chapter-attributed / Unassigned whole-book:</span>
                  <strong>
                    {tot.chapter_attributed_questions} / {tot.unassigned_whole_book_questions}
                  </strong>
                </div>
              </div>
            ))}
          </div>
        )}

        {err && (
          <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-800">
            {err}
          </div>
        )}

        {/* Table */}
        <div className="overflow-x-auto border border-slate-200 rounded-xl">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="py-2.5 px-3">Student</th>
                <th className="py-2.5 px-3">Subject & Chapter</th>
                <th className="py-2.5 px-3">Progress</th>
                <th className="py-2.5 px-3">Slides</th>
                <th className="py-2.5 px-3">Video Watch</th>
                <th className="py-2.5 px-3">Quiz</th>
                <th className="py-2.5 px-3">Questions asked from this chapter</th>
                <th className="py-2.5 px-3">Activity / Completed</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-500">
                    Loading progress rows...
                  </td>
                </tr>
              ) : rows.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-500">
                    No matching student records.
                  </td>
                </tr>
              ) : (
                rows.slice(0, 120).map((r) => {
                  const rowKey = `${r.student_id}:${r.chapter_id}`;
                  const isExp = expandedRowKey === rowKey;
                  const slideSecs = Object.entries(r.active_seconds_per_slide || {});
                  return (
                    <React.Fragment key={rowKey}>
                      <tr
                        className="border-b border-slate-100 hover:bg-slate-50/70 cursor-pointer"
                        onClick={() => setExpandedRowKey(isExp ? null : rowKey)}
                      >
                        <td className="py-2.5 px-3 font-semibold text-slate-900">
                          {r.student_name}
                          <span className="block text-[10px] font-normal text-slate-500">{r.classroom_name}</span>
                        </td>
                        <td className="py-2.5 px-3">
                          <span className="text-[10px] font-bold uppercase text-indigo-700">{r.subject_name}</span>
                          <span className="block font-medium text-slate-900">
                            Ch {r.chapter_number}: {r.chapter_title}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 min-w-[125px]">
                          <div className="flex items-center justify-between mb-1">
                            <span className="font-bold">{Math.round(r.completion_pct)}%</span>
                            <span
                              className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                                r.completion_status === "completed"
                                  ? "bg-emerald-50 text-emerald-700"
                                  : r.completion_status === "in_progress"
                                  ? "bg-amber-50 text-amber-800"
                                  : "bg-slate-100 text-slate-600"
                              }`}
                            >
                              {r.completion_status.replace("_", " ")}
                            </span>
                          </div>
                          <progress value={r.completion_pct} max={100} className="w-full h-1.5 accent-indigo-600" />
                        </td>
                        <td className="py-2.5 px-3">
                          <span className="font-bold">{r.distinct_slides_viewed}/{r.scene_count}</span>
                          <span className="block text-[10px] text-slate-500">
                            Last #{r.last_slide_number} · {formatSecShort(r.total_slide_seconds)}
                          </span>
                        </td>
                        <td className="py-2.5 px-3">
                          {r.video_tracking_status !== "unavailable" ? (
                            <span className="inline-flex items-center gap-1 font-mono font-bold text-slate-800">
                              <Clock size={12} /> {r.video_watch_hms}
                            </span>
                          ) : (
                            <span className="text-[11px] font-semibold text-slate-500">{r.video_watch_hms}</span>
                          )}
                        </td>
                        <td className="py-2.5 px-3">
                          <span className="font-bold text-slate-900">
                            {r.score_out_of_10 !== null ? `${r.score_out_of_10}/10` : r.quiz_state.replace("_", " ")}
                          </span>
                          <span className="block text-[10px] text-slate-500">{r.attempt_count} attempt(s)</span>
                        </td>
                        <td className="py-2.5 px-3 font-bold text-slate-900">
                          <span className="inline-flex items-center gap-1">
                            <MessageSquare size={12} className="text-amber-600" />
                            {r.questions_asked_from_chapter}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 text-[11px] text-slate-600">
                          {r.completed_at ? (
                            <span className="text-emerald-700 font-semibold">
                              Done {r.completed_at.slice(0, 10)}
                            </span>
                          ) : r.last_activity_at ? (
                            <span>Active {r.last_activity_at.slice(0, 10)}</span>
                          ) : (
                            <span>—</span>
                          )}
                        </td>
                      </tr>
                      {isExp && (
                        <tr className="bg-indigo-50/40 border-b border-indigo-100">
                          <td colSpan={8} className="px-4 py-3 text-[11px]">
                            <p className="font-bold text-slate-800 mb-1.5">Active Time per Slide:</p>
                            {slideSecs.length === 0 ? (
                              <span className="text-slate-500">No slide activity recorded yet.</span>
                            ) : (
                              <div className="flex flex-wrap gap-2">
                                {slideSecs.map(([sid, sec]) => (
                                  <span
                                    key={sid}
                                    className="px-2 py-0.5 rounded bg-white border border-slate-200 font-semibold"
                                  >
                                    Slide {sid}: {formatSecShort(sec)}
                                  </span>
                                ))}
                              </div>
                            )}
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Chapter Video Verification & Safety Manager */}
      <details open className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
        <summary className="font-bold text-sm text-slate-900 cursor-pointer flex flex-wrap items-center justify-between gap-2">
          <span className="flex flex-wrap items-center gap-2">
            <Video className="w-4 h-4 text-rose-600" />
            Chapter Video Verification & Made-for-Kids Review ({videos.length} chapters)
            {ytApiConfigured === true && (
              <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                YouTube API Connected
              </span>
            )}
            {ytApiConfigured === false && (
              <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200">
                YouTube API Key Missing
              </span>
            )}
          </span>
          <label
            className="text-xs font-medium text-slate-600 flex items-center gap-1.5"
            onClick={(e) => e.stopPropagation()}
          >
            <input
              type="checkbox"
              checked={onlyUnresolved}
              onChange={(e) => setOnlyUnresolved(e.target.checked)}
            />
            Show unresolved / needs review only
          </label>
        </summary>

        {videoNotice && (
          <div role="status" className="rounded-xl bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-950">
            {videoNotice}
          </div>
        )}

        {editChapter && (
          <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <strong className="text-slate-900">
                Assign Verified YouTube Video — {editChapter.title} ({editChapter.chapter_id})
              </strong>
              <button type="button" onClick={() => setEditChapter(null)} className="text-slate-600 underline cursor-pointer">
                Close
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={searchQueryInput}
                onChange={(e) => setSearchQueryInput(e.target.value)}
                placeholder="Optional custom YouTube search query (leave blank for auto Maharashtra Board query)"
                className="flex-1 min-w-[240px] border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
              />
              <button
                type="button"
                disabled={searchingYt}
                onClick={async () => {
                  setSearchingYt(true);
                  setVideoNotice(null);
                  try {
                    const res = await api.searchFacultyStd4Videos(
                      editChapter.subject_id,
                      editChapter.chapter_id,
                      searchQueryInput.trim() || undefined
                    );
                    setSearchResults(res.candidates || []);
                    setYtApiConfigured(res.api_configured);
                    if (res.message) {
                      setVideoNotice(res.message);
                    } else if ((res.candidates || []).length === 0) {
                      setVideoNotice("No embeddable YouTube candidates found for this query.");
                    }
                  } catch (e) {
                    setVideoNotice(e instanceof Error ? e.message : "YouTube search failed.");
                  } finally {
                    setSearchingYt(false);
                  }
                }}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white border border-slate-300 font-semibold cursor-pointer disabled:opacity-50"
              >
                <Search size={13} /> {searchingYt ? "Searching..." : "Search YouTube API"}
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={vidInput}
                onChange={(e) => setVidInput(e.target.value)}
                placeholder="YouTube Video ID or URL"
                className="flex-1 min-w-[200px] border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
              />
              <input
                type="text"
                value={fallbackInput}
                onChange={(e) => setFallbackInput(e.target.value)}
                placeholder="Optional fallback Video ID"
                className="w-48 border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
              />
              <select
                value={mfkOverride}
                onChange={(e) => setMfkOverride(e.target.value)}
                aria-label="Made for Kids status"
                className="border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
              >
                <option value="">Auto-detect via YouTube API</option>
                <option value="true">Made for Kids (tracking OFF)</option>
                <option value="false">Not Made for Kids (tracking ON if approved)</option>
                <option value="unknown">Unknown (tracking OFF)</option>
              </select>
            </div>

            {searchResults.length > 0 && (
              <div className="space-y-1.5">
                {searchResults.map((cand) => (
                  <div
                    key={String(cand.youtube_video_id)}
                    className="flex items-center justify-between gap-2 bg-white p-2 rounded-lg border border-slate-200"
                  >
                    <div>
                      <span className="font-bold">{String(cand.title)}</span>
                      <span className="block text-[11px] text-slate-600">
                        {String(cand.channel_title || "YouTube")}
                        {cand.duration_seconds ? ` · ${formatSecShort(Number(cand.duration_seconds))}` : ""}
                        {" · "}Embeddable: {cand.embeddable ? "Yes" : "No"}
                        {" · "}India: {cand.available_in_in ? "Yes" : "No"}
                      </span>
                      <span className="block text-[11px] text-slate-500">
                        Views: {String(cand.raw_view_count ?? "—")} · Likes: {String(cand.raw_like_count ?? "—")} · Comments:{" "}
                        {String(cand.raw_comment_count ?? "—")} · MadeForKids: {String(cand.made_for_kids)} · Tracking:{" "}
                        {cand.tracking_allowed ? "Allowed" : "Off"}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setVidInput(String(cand.youtube_video_id));
                        setMfkOverride("");
                      }}
                      className="px-2.5 py-1 rounded bg-indigo-600 text-white font-semibold cursor-pointer shrink-0"
                    >
                      Select
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={notesInput}
                onChange={(e) => setNotesInput(e.target.value)}
                placeholder="Educator review notes (required when YouTube comments are disabled)"
                className="flex-1 min-w-[220px] border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
              />
              <button
                type="button"
                disabled={savingVideo || !vidInput.trim()}
                onClick={async () => {
                  setSavingVideo(true);
                  try {
                    await api.saveFacultyStd4Video(editChapter.chapter_id, {
                      subject_id: editChapter.subject_id,
                      youtube_video_id: vidInput,
                      fallback_video_id: fallbackInput,
                      made_for_kids: mfkOverride || undefined,
                      educator_notes: notesInput,
                      review_status: "approved",
                      verify_with_api: true,
                    });
                    setVideoNotice("Saved and verified video via YouTube Data API v3.");
                    setEditChapter(null);
                    void loadVideos();
                  } catch (e) {
                    setVideoNotice(e instanceof Error ? e.message : "Failed to save video.");
                  } finally {
                    setSavingVideo(false);
                  }
                }}
                className="px-4 py-1.5 rounded-lg bg-emerald-600 text-white font-bold cursor-pointer disabled:opacity-50"
              >
                {savingVideo ? "Saving..." : "Save Verified Video"}
              </button>
            </div>
          </div>
        )}

        <div className="max-h-72 overflow-y-auto border border-slate-200 rounded-xl divide-y divide-slate-100 text-xs">
          {videos.slice(0, 120).map((v) => (
            <div key={String(v.video_record_id)} className="px-3 py-2 flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-bold text-slate-900">
                  {String(v.subject_id)} · {String(v.chapter_id)}
                </span>
                <span className="ml-2 text-slate-600">{String(v.title || "")}</span>
                <span className="block text-[11px] text-slate-500">
                  Status: {String(v.review_status)} · MadeForKids: {String(v.made_for_kids)} · Video ID:{" "}
                  {String(v.youtube_video_id || "None")}
                  {v.channel_title ? ` · ${String(v.channel_title)}` : ""}
                </span>
              </div>
              <div className="flex items-center gap-2">
                {v.review_status === "approved" ? (
                  <span className="inline-flex items-center gap-1 text-emerald-700 font-bold">
                    <CheckCircle2 size={13} /> Approved
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-amber-700 font-bold">
                    <AlertTriangle size={13} /> {String(v.review_status)}
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => {
                    setEditChapter({
                      subject_id: String(v.subject_id),
                      chapter_id: String(v.chapter_id),
                      title: String(v.title || v.chapter_id),
                    });
                    setVidInput(String(v.youtube_video_id || ""));
                    setFallbackInput(String(v.fallback_video_id || ""));
                    setMfkOverride("");
                    setSearchQueryInput("");
                    setNotesInput(String(v.educator_notes || ""));
                    setSearchResults([]);
                  }}
                  className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold cursor-pointer"
                >
                  Review / Edit
                </button>
              </div>
            </div>
          ))}
        </div>
      </details>
    </div>
  );
}
