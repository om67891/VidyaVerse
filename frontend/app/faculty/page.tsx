"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Users, Calendar, BarChart3, Megaphone, Sparkles, UploadCloud, FileCheck2, Download, UserPlus } from "lucide-react";
import Navbar from "@/components/Navbar";
import TestReview from "@/components/std4/TestReview";
import FacultyStd4Panel from "@/components/std4/FacultyStd4Panel";
import { useAuth } from "@/components/auth/AuthContext";
import { api } from "@/lib/api";

interface Classroom {
  classroom_id: string;
  name: string;
  board_id: string;
  standard: number;
  section: string;
}

export default function FacultyPortalPage() {
  const { user, loading: authLoading } = useAuth();
  const [classrooms, setClassrooms] = useState<Classroom[]>([]);
  const [selectedCls, setSelectedCls] = useState<string>("");
  const [analytics, setAnalytics] = useState<Record<string, unknown> | null>(null);
  const [roster, setRoster] = useState<Array<Record<string, unknown>>>([]);
  const [syllabus, setSyllabus] = useState<Array<Record<string, unknown>>>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Quick interactive forms
  const [enrollUsername, setEnrollUsername] = useState("");
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");
  const [fbStudentId, setFbStudentId] = useState("");
  const [fbMsg, setFbMsg] = useState("");
  const [taSubject, setTaSubject] = useState("history");
  const [taTask, setTaTask] = useState("lesson_plan");
  const [taNote, setTaNote] = useState("");
  const [taDraft, setTaDraft] = useState<string | null>(null);

  useEffect(() => {
    if (!user || (user.role !== "faculty" && user.role !== "admin")) return;
    let active = true;
    api
      .getMyClassrooms()
      .then((res) => {
        if (!active) return;
        const list = (res.classrooms || []) as unknown as Classroom[];
        setClassrooms(list);
        if (list.length > 0) {
          const preferred = list.find((c) => c.classroom_id === "cls_demo_std4") || list.find((c) => c.classroom_id === "cls_demo_std10") || list[0];
          setSelectedCls((prev) => prev || preferred.classroom_id);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user]);

  const loadClassroomData = useCallback(async () => {
    if (!selectedCls) return;
    try {
      const [rRes, aRes, sRes] = await Promise.all([
        api.request<{ students: Array<Record<string, unknown>> }>(`/api/faculty/classrooms/${selectedCls}/roster`),
        api.request<Record<string, unknown>>(`/api/faculty/classrooms/${selectedCls}/analytics`),
        api.request<{ schedules: Array<Record<string, unknown>> }>(`/api/faculty/classrooms/${selectedCls}/syllabus`),
      ]);
      setRoster(rRes.students || []);
      setAnalytics(aRes);
      setSyllabus(sRes.schedules || []);
      if (rRes.students?.length && !fbStudentId) {
        setFbStudentId(String(rRes.students[0].user_id));
      }
    } catch {}
  }, [selectedCls, fbStudentId]);

  useEffect(() => {
    if (!selectedCls) return;
    let active = true;
    Promise.all([
      api.request<{ students: Array<Record<string, unknown>> }>(`/api/faculty/classrooms/${selectedCls}/roster`),
      api.request<Record<string, unknown>>(`/api/faculty/classrooms/${selectedCls}/analytics`),
      api.request<{ schedules: Array<Record<string, unknown>> }>(`/api/faculty/classrooms/${selectedCls}/syllabus`),
    ])
      .then(([rRes, aRes, sRes]) => {
        if (!active) return;
        setRoster(rRes.students || []);
        setAnalytics(aRes);
        setSyllabus(sRes.schedules || []);
        setFbStudentId(rRes.students?.length ? String(rRes.students[0].user_id) : "");
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [selectedCls]);

  if (!authLoading && (!user || (user.role !== "faculty" && user.role !== "admin"))) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar />
        <main className="max-w-lg mx-auto mt-16 p-6 bg-white border border-slate-200 rounded-2xl text-center space-y-4">
          <h1 className="text-xl font-bold text-slate-900">Faculty Authorization Required</h1>
          <p className="text-sm text-slate-600">Sign in through Faculty Login to manage classrooms, assessments, and student analytics.</p>
          <Link href="/login" className="inline-block px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold">
            Go to Faculty Sign In
          </Link>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900">Faculty Workspace</h1>
            <p className="text-sm text-slate-600">Manage classrooms, syllabus schedules, student analytics, and AI teaching prep</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href="/faculty/assessments" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700">
              <FileCheck2 size={15} />
              Question Bank & Assessments
            </Link>
            <Link href="/faculty/upload" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white border border-slate-300 text-slate-800 text-xs font-semibold hover:bg-slate-50">
              <UploadCloud size={15} />
              Resource Library & Uploads
            </Link>
          </div>
        </div>

        {/* Classroom Switcher */}
        <div className="bg-white border border-slate-200 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3 max-w-full">
            <Users className="text-indigo-600 w-5 h-5" />
            <label htmlFor="cls-select" className="text-sm font-bold text-slate-900">Active Classroom:</label>
            <select
              id="cls-select"
              value={selectedCls}
              onChange={(e) => setSelectedCls(e.target.value)}
              className="max-w-full border border-slate-300 rounded-xl px-3 py-1.5 text-sm bg-white"
            >
              {classrooms.map((c) => (
                <option key={c.classroom_id} value={c.classroom_id}>
                  {c.name} (Std {c.standard} • {c.section})
                </option>
              ))}
            </select>
          </div>
          {selectedCls && (
            <a
              href={`/api/faculty/classrooms/${encodeURIComponent(selectedCls)}/analytics/export`}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 text-xs font-semibold hover:bg-emerald-100"
            >
              <Download size={14} />
              Export Analytics CSV
            </a>
          )}
        </div>

        {statusMsg && (
          <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl px-4 py-2.5 text-xs font-medium">
            {statusMsg}
          </div>
        )}

        <TestReview/>
        <FacultyStd4Panel classroomId={selectedCls} />

        {/* Analytics Overview + Roster */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-indigo-600" />
              Classroom Analytics & Denominators
            </h2>
            {analytics && (
              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3">
                  <div className="text-[11px] text-slate-500">Enrolled</div>
                  <div className="text-lg font-bold text-slate-900">{String(analytics.enrolled_count ?? 0)}</div>
                </div>
                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3">
                  <div className="text-[11px] text-slate-500">Published Tests</div>
                  <div className="text-lg font-bold text-slate-900">{String(analytics.published_assessments_count ?? 0)}</div>
                </div>
                <div className="bg-slate-50 border border-slate-200 rounded-xl p-3">
                  <div className="text-[11px] text-slate-500">Class Avg</div>
                  <div className="text-lg font-bold text-indigo-700">
                    {analytics.class_average_pct !== null && analytics.class_average_pct !== undefined ? `${analytics.class_average_pct}%` : "N/A"}
                  </div>
                </div>
              </div>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2">Student</th>
                    <th className="py-2">Tests</th>
                    <th className="py-2">Score</th>
                    <th className="py-2">Practice</th>
                  </tr>
                </thead>
                <tbody>
                  {((analytics?.students as Array<Record<string, unknown>>) || []).map((s) => (
                    <tr key={String(s.student_id)} className="border-b border-slate-100">
                      <td className="py-2 font-medium text-slate-900">{String(s.display_name)}</td>
                      <td className="py-2">{String(s.assessments_submitted)}/{String(s.assessments_assigned)}</td>
                      <td className="py-2">{String(s.assessment_marks_earned)}/{String(s.assessment_marks_possible)}</td>
                      <td className="py-2">{String(s.practice_correct)}/{String(s.practice_attempts)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <UserPlus className="w-5 h-5 text-emerald-600" />
              Classroom Roster & Quick Enroll
            </h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!enrollUsername.trim() || !selectedCls) return;
                await api.request(`/api/faculty/classrooms/${selectedCls}/enroll`, {
                  method: "POST",
                  body: JSON.stringify({ student_username_or_id: enrollUsername.trim() }),
                });
                setEnrollUsername("");
                setStatusMsg("Student enrolled into classroom.");
                loadClassroomData();
              }}
              className="flex gap-2"
            >
              <input
                value={enrollUsername}
                onChange={(e) => setEnrollUsername(e.target.value)}
                placeholder="Student username (e.g. student1)"
                className="flex-1 border border-slate-300 rounded-lg px-3 py-1.5 text-xs"
              />
              <button type="submit" className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold cursor-pointer">
                Enroll
              </button>
            </form>
            <div className="space-y-1.5 max-h-48 overflow-y-auto">
              {roster.map((st) => (
                <div key={String(st.user_id)} className="flex items-center justify-between text-xs border border-slate-100 rounded-lg px-3 py-2">
                  <span className="font-semibold text-slate-900">{String(st.display_name)}</span>
                  <span className="text-slate-500">@{String(st.username)} {st.roll_number ? `• Roll ${st.roll_number}` : ""}</span>
                </div>
              ))}
            </div>
          </section>
        </div>

        {/* Announcements & Teacher Feedback */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Megaphone className="w-5 h-5 text-amber-600" />
              Post Classroom Announcement
            </h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!selectedCls || !annTitle.trim() || !annBody.trim()) return;
                await api.request(`/api/faculty/classrooms/${selectedCls}/announcements`, {
                  method: "POST",
                  body: JSON.stringify({ title: annTitle, body: annBody }),
                });
                setAnnTitle("");
                setAnnBody("");
                setStatusMsg("Announcement posted to enrolled students.");
              }}
              className="space-y-2"
            >
              <input
                value={annTitle}
                onChange={(e) => setAnnTitle(e.target.value)}
                placeholder="Announcement title"
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs"
              />
              <textarea
                value={annBody}
                onChange={(e) => setAnnBody(e.target.value)}
                placeholder="Message to class..."
                rows={2}
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs"
              />
              <button type="submit" className="px-4 py-2 rounded-lg bg-amber-600 text-white text-xs font-semibold cursor-pointer">
                Publish Announcement
              </button>
            </form>
          </section>

          <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Calendar className="w-5 h-5 text-blue-600" />
              Send Individual Student Feedback
            </h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!selectedCls || !fbStudentId || !fbMsg.trim()) return;
                await api.request(`/api/faculty/classrooms/${selectedCls}/feedback`, {
                  method: "POST",
                  body: JSON.stringify({ student_id: fbStudentId, message: fbMsg }),
                });
                setFbMsg("");
                setStatusMsg("Feedback delivered to student's dashboard.");
              }}
              className="space-y-2"
            >
              <select
                value={fbStudentId}
                onChange={(e) => setFbStudentId(e.target.value)}
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs bg-white"
              >
                {roster.map((st) => (
                  <option key={String(st.user_id)} value={String(st.user_id)}>
                    {String(st.display_name)}
                  </option>
                ))}
              </select>
              <textarea
                value={fbMsg}
                onChange={(e) => setFbMsg(e.target.value)}
                placeholder="Write constructive feedback & practice guidance..."
                rows={2}
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-xs"
              />
              <button type="submit" className="px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-semibold cursor-pointer">
                Send Feedback
              </button>
            </form>
          </section>
        </div>

        {selectedCls && <TeachingPlan key={selectedCls} classroom={selectedCls} schedules={syllabus}/>}
        {/* AI Teaching Assistant */}
        <section className="bg-white border border-slate-200 rounded-2xl p-5 space-y-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-purple-600" />
            Curriculum-Grounded AI Teaching Assistant
          </h2>
          <div className="flex flex-wrap gap-2">
            <select value={taSubject} onChange={(e) => setTaSubject(e.target.value)} className="border border-slate-300 rounded-lg px-3 py-1.5 text-xs bg-white">
              <option value="history">History</option>
              <option value="mathematics">Mathematics</option>
              <option value="evs">EVS</option>
              <option value="geography">Geography</option>
              <option value="science_1">Science 1</option>
              <option value="science_2">Science 2</option>
              <option value="hindi">Hindi</option>
              <option value="marathi">Marathi</option>
            </select>
            <select value={taTask} onChange={(e) => setTaTask(e.target.value)} className="border border-slate-300 rounded-lg px-3 py-1.5 text-xs bg-white">
              <option value="lesson_plan">Lesson Plan</option>
              <option value="worksheet">Practice Worksheet</option>
              <option value="concept_summary">Concept Summary</option>
              <option value="exam_questions">Board-Style Questions</option>
            </select>
            <input
              value={taNote}
              onChange={(e) => setTaNote(e.target.value)}
              placeholder="Topic focus (e.g. Pythagoras theorem or Treaty of Purandar)"
              className="flex-1 min-w-[200px] border border-slate-300 rounded-lg px-3 py-1.5 text-xs"
            />
            <button
              type="button"
              onClick={async () => {
                try {
                setTaDraft("Preparing a draft…");
                const res = await api.request<{ draft: string }>("/api/faculty/teaching-assistant", {
                  method: "POST",
                  body: JSON.stringify({ task: taTask, subject_id: taSubject, prompt_note: taNote }),
                });
                setTaDraft(res.draft);
                } catch(err) { setTaDraft(String(err)); }
              }}
              className="px-4 py-1.5 rounded-lg bg-purple-600 text-white text-xs font-semibold cursor-pointer"
            >
              Generate Draft
            </button>
          </div>
          {taDraft && (
            <pre className="bg-slate-50 border border-slate-200 rounded-xl p-4 text-xs text-slate-800 whitespace-pre-wrap max-h-64 overflow-y-auto">
              {taDraft}
            </pre>
          )}
          {syllabus.length > 0 && <p className="text-[11px] text-slate-500">Tracked syllabus schedules in classroom: {syllabus.length}</p>}
        </section>
      </main>
    </div>
  );
}

type Candidate = {candidate_name:string; proposal_id?:string; evidence:{chapter_id:string;excerpt:string;chunk_id:string}[]};
function TeachingPlan({classroom,schedules}:{classroom:string;schedules:Record<string,unknown>[]}){
  const [books,setBooks]=useState<Awaited<ReturnType<typeof api.getSubjects>>>([]);
  const [subject,setSubject]=useState("history");
  const [chapter,setChapter]=useState("");
  const [people,setPeople]=useState<Candidate[]>([]);
  const [notice,setNotice]=useState("");
  const [pending,setPending]=useState(false);
  useEffect(()=>{api.getSubjects().then(setBooks).catch(e=>setNotice(String(e)))},[]);
  const chapters=books.find(b=>b.subject_id===subject)?.chapters || [];
  const current=schedules.find(s=>s.chapter_id===chapter);
  const action="bg-indigo-700 text-white px-3 py-2 rounded-lg disabled:opacity-50";
  async function loadPeople(){
    setPending(true);
    try{
      const [list,queue]=await Promise.all([
        api.request<{candidates:Candidate[]}>("/api/faculty/personas/discover?subject_id="+subject),
        api.request<{proposals:Candidate[]}>("/api/faculty/personas/proposals?status=pending&subject_id="+subject)
      ]);
      setPeople([...queue.proposals,...list.candidates.filter(c=>!queue.proposals.some(q=>q.candidate_name===c.candidate_name))]);
      if(!list.candidates.length && !queue.proposals.length)setNotice("No candidates for this subject.");
    }catch(e){setNotice(String(e))}finally{setPending(false)}
  }
  async function save(path:string,body:unknown){
    setPending(true);
    try{
      await api.request(path,{method:"POST",body:JSON.stringify(body)});
      setNotice("Saved.");
      if(path.includes("/personas/")) await loadPeople();
    }catch(e){setNotice(String(e))}finally{setPending(false)}
  }
  return <details className="bg-white p-5 border border-slate-200 rounded-2xl text-sm space-y-3">
    <summary className="font-bold cursor-pointer">Syllabus & guide review</summary>
    <div className="flex flex-wrap gap-2">
      <select aria-label="Syllabus subject" className="border p-2 rounded-lg max-w-full" disabled={pending} value={subject} onChange={e=>{setSubject(e.target.value);setChapter("");setPeople([]);setNotice("")}}>
        {books.map(b=><option key={b.subject_id} value={b.subject_id}>{b.name}</option>)}
      </select>
      <select aria-label="Syllabus chapter" className="border p-2 rounded-lg max-w-full" value={chapter} onChange={e=>setChapter(e.target.value)}>
        <option value="">Choose a chapter</option>
        {chapters.map(c=><option key={c.chapter_id} value={c.chapter_id}>{c.title}</option>)}
      </select>
    </div>
    {chapter && <form key={chapter} className="space-y-2" onSubmit={e=>{
      e.preventDefault();
      const fields=Object.fromEntries(new FormData(e.currentTarget));
      void save("/api/faculty/classrooms/"+classroom+"/syllabus",{subject_id:subject,chapter_id:chapter,...fields});
    }}>
      <textarea name="notes" aria-label="Syllabus notes" placeholder="Objectives and classroom activities" className="p-2 border rounded w-full" defaultValue={String(current?.notes||"")}/>
      <select name="status" aria-label="Chapter status" defaultValue={String(current?.status||"planned")} className="border rounded p-2 mr-2">
        <option value="planned">Planned</option><option value="in_progress">In progress</option><option value="completed">Complete</option>
      </select>
      <button className={action} disabled={pending}>Save syllabus</button>
    </form>}
    <button className={action} onClick={loadPeople} disabled={pending}>Review potential guides</button>
    <p role="status">{pending?"Working…":notice}</p>
    {people.map(c=><details className="border-t pt-2" key={c.candidate_name}>
      <summary className="cursor-pointer">{c.candidate_name} · {c.proposal_id?"Pending review":"Candidate"}</summary>
      {c.evidence.map(e=><p key={e.chunk_id} className="my-2">{e.chapter_id} · {e.excerpt}</p>)}
      {c.proposal_id ? ["approved","rejected"].map(decision=><button disabled={pending} key={decision} className={action+" mr-2"} onClick={()=>save("/api/faculty/personas/proposals/"+c.proposal_id+"/review",{decision,relevant_chapter_ids:[...new Set(c.evidence.map(e=>e.chapter_id))]})}>{decision==="approved"?"Approve for cited chapters":"Reject"}</button>) :
        <button className={action} disabled={pending} onClick={()=>save("/api/faculty/personas/propose",{subject_id:subject,...c})}>Propose guide</button>}
    </details>)}
  </details>
}
