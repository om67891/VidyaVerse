"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Send, CheckCircle2, ClipboardList, ArrowLeft } from "lucide-react";
import Navbar from "@/components/Navbar";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";

export default function FacultyAssessmentsPage() {
  const { user } = useAuth();
  const [classrooms, setClassrooms] = useState<Array<{ classroom_id: string; name: string }>>([]);
  const [selectedCls, setSelectedCls] = useState("");
  const [questions, setQuestions] = useState<Array<Record<string, unknown>>>([]);
  const [assessments, setAssessments] = useState<Array<Record<string, unknown>>>([]);
  const [selectedAssId, setSelectedAssId] = useState<string>("");
  const [attempts, setAttempts] = useState<Array<Record<string, unknown>>>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // New Question Form
  const [qSub, setQSub] = useState("mathematics");
  const [chapters,setChapters]=useState<Awaited<ReturnType<typeof api.getChapters>>>([]);
  const [chapter,setChapter]=useState("");
  const [difficulty,setDifficulty]=useState("medium");
  const [draft,setDraft]=useState<{explanation:string;citation:{chunk_id:string;physical_page:number;snippet:string}}>();
  const [drafting,setDrafting]=useState(false);
  const [reviewed,setReviewed]=useState(false);
  useEffect(()=>{
    let active=true;
    api.getChapters(qSub).then(c=>{if(active)setChapters(c)}).catch(e=>setStatusMsg(String(e)));
    return ()=>{active=false};
  },[qSub]);
  const [qType, setQType] = useState("mcq");
  const [qPrompt, setQPrompt] = useState("");
  const [qOptA, setQOptA] = useState("");
  const [qOptB, setQOptB] = useState("");
  const [qCorrectIdx, setQCorrectIdx] = useState(0);
  const [qNumVal, setQNumVal] = useState("");
  const [editing,setEditing]=useState<Record<string,unknown>>();
  const [filter,setFilter]=useState("");
  type Row = {prompt_text:string;options:[string,string];correct_index:number;marks:number};
  const [preview,setPreview]=useState<Row[]>([]);
  function resetSelection(){
    setEditing(undefined);setPreview([]);setQOptA("");setQOptB("");setQNumVal("");setReviewed(false);
  }
  function loadQuestion(q:Record<string,unknown>, edit=true){
    const opts=q.options as string[];
    const key=q.answer_key as Record<string,number>;
    setEditing(edit?q:undefined);setDraft(undefined);setChapter(String(q.chapter_id||""));
    setDifficulty(String(q.difficulty));setQType(String(q.question_type));setQMarks(Number(q.marks));
    setQPrompt(String(q.prompt_text));setQOptA(opts[0]||"");setQOptB(opts[1]||"");
    setQCorrectIdx(key.correct_index??0);setQNumVal(String(key.expected_value??""));
    document.querySelector("textarea")?.focus();
  }
  const [qMarks, setQMarks] = useState(2);

  // New Assessment Form
  const [assTitle, setAssTitle] = useState("");
  const [assKind, setAssKind] = useState("chapter_quiz");
  const [assDuration, setAssDuration] = useState(20);
  const [pickedQIds, setPickedQIds] = useState<string[]>([]);

  const loadAll = useCallback(async () => {
    if (!user) return;
    const [clsRes, qbRes, assRes] = await Promise.all([
      api.getMyClassrooms(),
      api.request<{ questions: Array<Record<string, unknown>> }>("/api/faculty/question-bank"),
      api.request<{ assessments: Array<Record<string, unknown>> }>("/api/faculty/assessments"),
    ]);
    const clsList = (clsRes.classrooms || []) as Array<{ classroom_id: string; name: string }>;
    setClassrooms(clsList);
    if (clsList.length > 0) setSelectedCls((prev) => prev || clsList[0].classroom_id);
    setQuestions(qbRes.questions || []);
    setAssessments(assRes.assessments || []);
  }, [user]);

  useEffect(() => {
    if (!user) return;
    let active = true;
    Promise.all([
      api.getMyClassrooms(),
      api.request<{ questions: Array<Record<string, unknown>> }>("/api/faculty/question-bank"),
      api.request<{ assessments: Array<Record<string, unknown>> }>("/api/faculty/assessments"),
    ])
      .then(([clsRes, qbRes, assRes]) => {
        if (!active) return;
        const clsList = (clsRes.classrooms || []) as Array<{ classroom_id: string; name: string }>;
        setClassrooms(clsList);
        if (clsList.length > 0) setSelectedCls((prev) => prev || clsList[0].classroom_id);
        setQuestions(qbRes.questions || []);
        setAssessments(assRes.assessments || []);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  const loadAttempts = async (assId: string) => {
    setSelectedAssId(assId);
    const res = await api.request<{ attempts: Array<Record<string, unknown>> }>(`/api/faculty/assessments/${assId}/attempts`);
    setAttempts(res.attempts || []);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <Link href="/faculty" className="text-xs font-semibold text-indigo-600 inline-flex items-center gap-1 hover:underline mb-1">
              <ArrowLeft size={13} /> Back to Faculty Workspace
            </Link>
            <h1 className="text-2xl font-extrabold text-slate-900">Question Bank & Versioned Assessments</h1>
          </div>
        </div>

        {statusMsg && (
          <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl px-4 py-2 text-xs font-medium">
            {statusMsg}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Add Question */}
          <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Plus size={18} className="text-indigo-600" />
              Add Question Bank Item
            </h2>
            <div className="grid grid-cols-3 gap-2">
              <select value={qSub} onChange={(e) => {resetSelection();setQSub(e.target.value);setPickedQIds([]);setChapter("");setDraft(undefined);setQPrompt("")}} className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs bg-white">
                <option value="mathematics">Mathematics</option>
                <option value="history">History</option>
                <option value="evs">EVS</option>
                <option value="geography">Geography</option>
                <option value="science_1">Science 1</option>
                <option value="science_2">Science 2</option>
                <option value="hindi">Hindi</option>
                <option value="marathi">Marathi</option>
              </select>
              <select value={qType} onChange={(e) => setQType(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs bg-white">
                <option value="mcq">MCQ</option>
                <option value="numeric">Numeric</option>
                <option value="short_answer">Short Answer</option>
                <option value="long_answer">Long Answer</option>
              </select>
              <input type="number" min={1} max={20} aria-label="Marks" value={qMarks} onChange={(e) => setQMarks(Number(e.target.value))} className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs" placeholder="Marks" />
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              <select aria-label="Question chapter" className="border p-2 rounded max-w-full" value={chapter} disabled={drafting} onChange={e=>{resetSelection();setChapter(e.target.value);setDraft(undefined);setQPrompt("");setPickedQIds([])}}>
                <option value="">Whole subject</option>
                {chapters.map(c=><option key={c.chapter_id} value={c.chapter_id}>{c.title}</option>)}
              </select>
              <select aria-label="Difficulty" className="border p-2 rounded" value={difficulty} onChange={e=>setDifficulty(e.target.value)}>
                {["easy","medium","hard"].map(d=><option key={d}>{d}</option>)}
              </select>
              <button disabled={!chapter || drafting} className="border rounded p-2 disabled:opacity-50" onClick={async()=>{
                setDrafting(true);
                try {
                  const r=await api.request<NonNullable<typeof draft> & {question:string;options:string[];correct_index:number}>("/api/faculty/question-bank/draft",{method:"POST",body:JSON.stringify({subject_id:qSub,chapter_id:chapter,difficulty})});
                  setEditing(undefined);setDraft(r);setReviewed(false);setQPrompt(r.question);setQType("mcq");setQOptA(r.options[0]);setQOptB(r.options[1]);setQCorrectIdx(r.correct_index);
                }catch(e){setStatusMsg(String(e))}finally{setDrafting(false)}
              }}>{drafting?"Drafting…":"Draft MCQ with Groq"}</button>
            </div>
            {draft && <div className="text-xs bg-amber-50 rounded p-3 space-y-2">
              <p>{draft.explanation}</p><blockquote>PDF p. {draft.citation.physical_page} · {draft.citation.snippet}</blockquote>
              <label><input type="checkbox" checked={reviewed} onChange={e=>setReviewed(e.target.checked)}/> I reviewed the question, key and source</label>
            </div>}
            <textarea
              value={qPrompt}
              onChange={(e) => setQPrompt(e.target.value)}
              placeholder="Enter question prompt..."
              rows={2}
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs"
            />
            {qType === "mcq" && (
              <div className="grid grid-cols-3 gap-2">
                <input value={qOptA} onChange={(e) => setQOptA(e.target.value)} placeholder="Option A" className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs" />
                <input value={qOptB} onChange={(e) => setQOptB(e.target.value)} placeholder="Option B" className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs" />
                <select value={qCorrectIdx} onChange={(e) => setQCorrectIdx(Number(e.target.value))} className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs bg-white">
                  <option value={0}>Correct: A</option>
                  <option value={1}>Correct: B</option>
                </select>
              </div>
            )}
            {qType === "numeric" && (
              <input value={qNumVal} onChange={(e) => setQNumVal(e.target.value)} placeholder="Expected numeric value (e.g. 12)" className="w-full border border-slate-300 rounded-lg px-3 py-1.5 text-xs" />
            )}
            <button
              type="button"
              onClick={async () => {
                if (draft && !reviewed) return setStatusMsg("Review the draft before saving.");
                if (!qPrompt.trim() || (qType==="numeric" && !qNumVal.trim())) return setStatusMsg("Enter the question and its answer key.");
                try {
                const options = qType === "mcq" ? [qOptA, qOptB] : [];
                const answer_key = qType === "mcq" ? { correct_index: qCorrectIdx } : qType === "numeric" ? { expected_value: Number(qNumVal || 0) } : {};
                await api.request("/api/faculty/question-bank", {
                  method: "POST",
                  body: JSON.stringify({ replaces:editing?.question_id, subject_id: qSub, standard: qSub==="history"?4:qSub==="evs"?5:10, chapter_id:chapter||null,difficulty,citation_chunk_id:draft?.citation.chunk_id??editing?.citation_chunk_id,rubric:editing?.rubric??{explanation:draft?.explanation}, question_type: qType, marks: qMarks, prompt_text: qPrompt, options, answer_key }),
                });
                setPickedQIds(ids=>ids.filter(id=>id!==editing?.question_id));
                setEditing(undefined);setPreview(rows=>rows.filter(r=>r.prompt_text!==qPrompt));
                setQPrompt("");setDraft(undefined);setQOptA("");setQOptB("");
                setStatusMsg("Question saved to school bank.");
                await loadAll();
                } catch (err) {setStatusMsg(String(err))}
              }}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold cursor-pointer"
            >
              {editing?"Save revision":"Save Question"}
            </button>
            {editing && <button className="ml-3 underline" onClick={()=>{resetSelection();setQPrompt("")}}>Cancel revision</button>}
            <details className="rounded-xl bg-indigo-50 p-3 text-sm">
              <summary className="cursor-pointer font-semibold">Import MCQs from JSON</summary>
              <p>Choose the subject and chapter above. Use an array of up to 50 rows. Review and save each question individually.</p>
              <code className="block text-xs break-all py-2">{JSON.stringify([{prompt_text:"3 × 4 = ?",options:["7","12"],correct_index:1,marks:2}])}</code>
              <input aria-label="Import questions" type="file" accept=".json" className="max-w-full" onChange={async e=>{
                const file=e.target.files?.[0];setPreview([]);if(!file)return;
                try{
                  if(file.size>100000)throw Error("File exceeds 100 KB");
                  const rows=JSON.parse(await file.text());
                  if(!Array.isArray(rows)||!rows.length||rows.length>50)throw Error("Use 1–50 rows");
                  const seen=new Set(questions.filter(q=>q.subject_id===qSub).map(q=>String(q.prompt_text).trim().toLowerCase()));
                  const valid:Row[]=[];
                  for(const [i,r] of rows.entries()){
                    if(typeof r?.prompt_text!=="string"||r.prompt_text.trim().length<3||!Array.isArray(r.options)||r.options.length!==2||
                      !r.options.every((o:unknown)=>typeof o==="string"&&o.trim())||r.options[0].trim().toLowerCase()===r.options[1].trim().toLowerCase()||
                      ![0,1].includes(r.correct_index)||!Number.isInteger(r.marks)||r.marks<1||r.marks>20)throw Error("Invalid row "+(i+1));
                    const k=r.prompt_text.trim().toLowerCase();
                    if(!seen.has(k))valid.push(r);
                    seen.add(k);
                  }
                  setPreview(valid);setStatusMsg(valid.length+" ready for review. Skipped "+(rows.length-valid.length)+" duplicates.");
                }catch(error){setStatusMsg(String(error))}
              }}/>
              {preview.map(r=><button key={r.prompt_text} className="block w-full text-left bg-white rounded-lg p-2 mt-2" onClick={()=>loadQuestion({...r,chapter_id:chapter,difficulty,question_type:"mcq",answer_key:r},false)}>Review · {r.prompt_text} · {r.marks} marks</button>)}
            </details>
          </section>

          {/* Build & Publish Assessment */}
          <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <ClipboardList size={18} className="text-emerald-600" />
              Create & Publish Versioned Assessment
            </h2>
            <div className="grid grid-cols-2 gap-2">
              <select value={selectedCls} onChange={(e) => setSelectedCls(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs bg-white">
                {classrooms.map((c) => (
                  <option key={c.classroom_id} value={c.classroom_id}>{c.name}</option>
                ))}
              </select>
              <select value={assKind} onChange={(e) => setAssKind(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 text-xs bg-white">
                <option value="chapter_quiz">Chapter Quiz</option>
                <option value="unit_test">Unit Test</option>
                <option value="board_paper">Board-style practice (unofficial)</option>
              </select>
            </div>
            <div className="flex gap-2">
              <input value={assTitle} onChange={(e) => setAssTitle(e.target.value)} placeholder="Assessment Title" className="flex-1 border border-slate-300 rounded-lg px-3 py-1.5 text-xs" />
              <input type="number" min={5} max={180} value={assDuration} onChange={(e) => setAssDuration(Number(e.target.value))} className="w-24 border border-slate-300 rounded-lg px-2 py-1.5 text-xs" />
            </div>
            <input aria-label="Filter questions" placeholder="Search by question, type or difficulty" className="border rounded-xl w-full px-3 py-2 text-sm" value={filter} onChange={e=>setFilter(e.target.value)}/>
            <div className="border border-slate-200 rounded-xl p-2 max-h-36 overflow-y-auto space-y-1">
              {questions.filter(q=>q.subject_id===qSub && [q.prompt_text,q.question_type,q.difficulty].join(" ").toLowerCase().includes(filter.toLowerCase()) && (!chapter || q.chapter_id===chapter)).map((q) => {
                const qid = String(q.question_id);
                const checked = pickedQIds.includes(qid);
                return (
                  <label key={qid} className="flex items-start gap-2 text-xs cursor-pointer">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setPickedQIds((prev) => (checked ? prev.filter((x) => x !== qid) : [...prev, qid]))
                      }
                    />
                    <span className="truncate">[{String(q.subject_id)} • {String(q.marks)}m] {String(q.prompt_text)}</span>
                    {(q.options as string[]).length<=2 && <button type="button" className="ml-auto text-indigo-700 underline" onClick={e=>{e.preventDefault();loadQuestion(q)}}>Edit</button>}
                  </label>
                );
              })}
            </div>
            <button
              type="button"
              onClick={async () => {
                if (!selectedCls || !assTitle.trim() || pickedQIds.length === 0) return setStatusMsg("Choose a class, title and questions.");
                try {
                const created = await api.request<{ assessment_id: string }>("/api/faculty/assessments", {
                  method: "POST",
                  body: JSON.stringify({
                    classroom_id: selectedCls,
                    title: assTitle,
                    kind: assKind,
                    subject_id: qSub, standard: qSub==="history"?4:qSub==="evs"?5:10,
                    chapter_id:chapter||null,
                    duration_minutes: assDuration,
                    question_ids: pickedQIds,
                  }),
                });
                await api.request(`/api/faculty/assessments/${created.assessment_id}/publish`, { method: "POST" });
                setAssTitle("");
                setPickedQIds([]);
                setStatusMsg("Assessment published.");
                await loadAll();
                } catch(err){setStatusMsg(String(err))}
              }}
              className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold cursor-pointer inline-flex items-center gap-1.5"
            >
              <Send size={13} />
              Create & Publish Version
            </button>
          </section>
        </div>

        {/* Assessments & Grading Table */}
        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <h2 className="text-base font-bold text-slate-900">Published Assessments & Student Submissions</h2>
          <div className="space-y-2">
            {assessments.map((a) => (
              <div key={String(a.assessment_id)} className="border border-slate-200 rounded-xl p-3 flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold text-slate-900 text-sm">{String(a.title)}</span>
                  <div className="text-slate-500">{String(a.subject_id)} • {String(a.total_marks)} marks • Status: {String(a.status)}</div>
                </div>
                <div className="flex gap-2">
                  {a.status === "draft" && (
                    <button
                      onClick={async () => {
                        await api.request(`/api/faculty/assessments/${a.assessment_id}/publish`, { method: "POST" });
                        loadAll();
                      }}
                      className="px-3 py-1 rounded bg-emerald-600 text-white font-semibold cursor-pointer"
                    >
                      Publish
                    </button>
                  )}
                  <button
                    onClick={() => loadAttempts(String(a.assessment_id))}
                    className="px-3 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold cursor-pointer"
                  >
                    Inspect Submissions
                  </button>
                </div>
              </div>
            ))}
          </div>

          {selectedAssId && (
            <div className="pt-4 border-t border-slate-200 space-y-2">
              <h3 className="text-sm font-bold text-slate-900">Submissions for {selectedAssId}</h3>
              {attempts.length === 0 ? (
                <p className="text-xs text-slate-500">No student submissions yet.</p>
              ) : (
                attempts.map((att) => (
                  <div key={String(att.attempt_id)} className="border border-slate-200 rounded-xl p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div>
                      <span className="font-bold text-slate-900">{String(att.display_name)}</span> ({String(att.status)}) — Score:{" "}
                      <strong>{String(att.final_score)}/{String(att.max_score)}</strong>
                    </div>
                    {(att.status === "submitted" || att.status === "graded") && (
                      <form className="w-full space-y-3" onSubmit={async e=>{
                        e.preventDefault();
                        const fields=new FormData(e.currentTarget);
                        const overrides=(att.answers as Record<string,unknown>[]).map(a=>{
                          const id=String(a.question_id);
                          return {question_id:id,new_marks:Number(fields.get(id)),feedback:fields.get("note"+id),reason:fields.get("reason")};
                        });
                        try {
                          await api.request("/api/faculty/assessments/attempts/"+att.attempt_id+"/grade",{method:"POST",body:JSON.stringify({overrides,release:false})});
                          await loadAttempts(selectedAssId);
                        } catch(err){setStatusMsg(String(err))}
                      }}>
                        {(att.answers as Record<string,unknown>[]).map(a=><div key={String(a.question_id)} className="space-y-2 p-3 bg-slate-50 rounded-xl">
                          <strong>{String(a.prompt_text)}</strong>
                          <p>Response · {Object.values(JSON.parse(String(a.answer_json))).join(", ")}</p>
                          <input required className="p-2 border rounded" aria-label="Marks" type="number" min="0" step="0.5" max={Number(a.max_marks)} name={String(a.question_id)} defaultValue={Number(a.awarded_marks)}/> / {String(a.max_marks)}
                          <input className="p-2 border rounded w-full" aria-label="Feedback" name={"note"+a.question_id} defaultValue={String(a.rubric_feedback||"")}/>
                        </div>)}
                        <input required name="reason" placeholder="Reason for grading" className="border p-2 rounded"/>
                        <button className="p-2 bg-slate-900 text-white rounded">Save grades</button>
                      </form>)}
                    {att.status === "graded" && (
                      <button
                        onClick={async () => {
                          await api.request(`/api/faculty/assessments/attempts/${att.attempt_id}/grade`, {
                            method: "POST",
                            body: JSON.stringify({ overrides: [], release: true }),
                          });
                          setStatusMsg("Result verified and released to student.");
                          loadAttempts(selectedAssId);
                        }}
                        className="px-3 py-1 rounded bg-indigo-600 text-white font-semibold cursor-pointer inline-flex items-center gap-1"
                      >
                        <CheckCircle2 size={13} />
                        Release Result
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
