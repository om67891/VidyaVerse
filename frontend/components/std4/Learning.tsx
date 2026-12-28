"use client";
import { useState, useEffect, createContext, useContext, ReactNode, CSSProperties } from "react";
import Link from "next/link";
import { useRouter, usePathname, useParams } from "next/navigation";
import { BookOpen, House, ClipboardList, NotebookText, Megaphone, PanelLeft, LogOut, Sparkles, ChevronRight, Play, Menu, LibraryBig, ScrollText } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/auth/AuthContext";
import Tutor from "./Tutor";
import Reader from "./SlideDeckExperience";
import QuizLockBanner, { useQuizChatLock } from "@/components/QuizLockBanner";

type Chapter = { id: string; number: number; title: string; ready: boolean; illustrated?: boolean; pct: number; thumb: string | null };
type Subject = { id: string; title: string; pct: number; chapters: Chapter[] };
type LastVisit = { subject_id: string; chapter_id: string; title: string; number: number; pct: number; last_activity_at: string };
type Library = { subjects: Subject[]; last: string | null; last_visit?: LastVisit | null };
type Work = {
  assigned_assessments: { assessment_id: string; title: string; duration_minutes: number; attempt_status: string }[];
  teacher_feedback: { message: string; faculty_name: string }[];
  announcements: { title: string; body: string; classroom_name: string }[];
};

export const ChatContext = createContext<{ open: (subject: string, origin?: string) => void; subject: string }>({ open: () => {}, subject: "" });
const nav = [
  ["/student/dashboard", "Dashboard", House],
  ["/subjects", "Subjects", BookOpen],
  ["/student/tests", "Tests & Work", ClipboardList],
  ["/student/notes", "Teacher Notes", NotebookText],
  ["/student/news", "Announcements", Megaphone],
] as const;

export const nameOf = (id: string) =>
  ({ english: "English", marathi: "Marathi", mathematics: "Mathematics", evs1: "EVS 1", history: "History" }[id] || id);
export const pathFor = (sub: string, cid: string) => "/subjects/" + sub + "/chapters/" + cid;
const artFor = (sub: string) => (["english", "marathi", "mathematics", "evs1", "history"].includes(sub) ? `/learning/${sub}.webp` : "/learning/history.webp");

export function Frame({ children }: { children: ReactNode }) {
  const { user, loading, logout } = useAuth();
  const path = usePathname();
  const params = useParams<{ subjectId?: string }>();
  const router = useRouter();
  const [rail, setRail] = useState(false);
  const [menu, setMenu] = useState(false);
  const [dock, setDock] = useState({ subject: "", origin: "", path: "" });
  const active = dock.path === path ? dock.subject : "";
  const open = (subject: string, origin = "") => {
    setDock({ subject, origin, path });
    setMenu(false);
  };
  const { quizLock } = useQuizChatLock();
  const railSubject = typeof params?.subjectId === "string" ? params.subjectId : "history";

  useEffect(() => {
    if (!loading && !user) router.replace("/login?portal=student");
    else if (user && user.role !== "student") router.replace("/faculty");
  }, [loading, user, router]);

  useEffect(() => {
    function esc(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setMenu(false);
        setDock({ subject: "", origin: "", path: "" });
      }
    }
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);

  if (!user || user.role !== "student") return <div className="vv wait">Opening your classroom…</div>;
  return (
    <ChatContext.Provider value={{ open, subject: active }}>
      <div className={"vv shell " + (rail ? "rail " : "") + (menu ? "drawer " : "") + (active ? "docked" : "")}>
        <header className="mast">
          <button className="mobile" aria-label="Toggle menu" onClick={() => setMenu(!menu)}><Menu /></button>
          <Link href="/student/dashboard" className="wordmark"><BookOpen />VidyaVerse</Link>
          <span className="grade">Maharashtra State Board　 ·　 Standard IV</span>
          <button className="goldline push" onClick={() => open(active === "global" ? "" : "global")}>
            <Sparkles size={16} /> Global AI
          </button>
          <span className="badge" title={user.display_name}>{user.display_name.slice(0, 1)}</span>
          <button
            title="Sign out"
            aria-label="Sign out"
            onClick={() => logout().then(() => router.replace("/login"))}
          >
            <LogOut size={19} />
          </button>
        </header>
        {menu && <button aria-label="Dismiss menu" className="veil" onClick={() => setMenu(false)} />}
        <aside className="railnav" style={{ "--rail-art": `url(${artFor(railSubject)})` } as CSSProperties}>
          <button className="collapse" aria-label="Collapse or expand sidebar" onClick={() => setRail(!rail)}>
            <PanelLeft size={18} /><span>Menu</span>
          </button>
          {nav.map(([href, label, Icon]) => (
            <Link
              key={href}
              href={href}
              onClick={() => setMenu(false)}
              title={label}
              aria-label={label}
              className={path.startsWith(href) ? "chosen" : ""}
            >
              <Icon size={19} /><span>{label}</span>
            </Link>
          ))}
        </aside>
        <div className="paper">
          <QuizLockBanner lock={quizLock} />
          {children}
        </div>
        {active && <Tutor key={active + ":" + dock.origin} subject={active} origin={dock.origin} close={() => open("")} />}
      </div>
    </ChatContext.Provider>
  );
}

export function useFetch<T>(url: string) {
  const [res, set] = useState<{ url: string; data?: T; error?: string }>({ url: "" });
  useEffect(() => {
    let here = true;
    if (url)
      api
        .request<T>(url)
        .then((data) => {
          if (here) set({ url, data });
        })
        .catch((e) => {
          if (here) set({ url, error: String(e) });
        });
    return () => {
      here = false;
    };
  }, [url]);
  return res.url === url ? res : { url };
}

function Bar({ value }: { value: number }) {
  return <progress aria-label="Completion" value={value} max={100} />;
}

export function LibraryPage({ view }: { view: "home" | "subjects" | "detail" | "reader" | "notes" | "news" }) {
  const { subjectId, chapterId } = useParams<{ subjectId: string; chapterId: string }>();
  const { user } = useAuth();
  const { open } = useContext(ChatContext);
  const { data, error } = useFetch<Library>("/api/reader/catalog");
  const work = useFetch<Work>(["home", "notes", "news"].includes(view) ? "/api/student/dashboard" : "");
  const notes = useFetch<{ id: string; title: string }[]>(view === "notes" ? "/api/reader/notes" : "");

  // Record authentic chapter visits for ALL 5 subjects on successful reader load (no prefetch pollution).
  useEffect(() => {
    if (view !== "reader" || !data || !subjectId || !chapterId) return;
    const validSub = data.subjects.find((s) => s.id === subjectId);
    const validCh = validSub?.chapters.find((c) => c.id === chapterId);
    if (!validSub || !validCh) return;
    api
      .request("/api/reader/visit", {
        method: "POST",
        body: JSON.stringify({ subject_id: subjectId, chapter_id: chapterId }),
      })
      .catch(() => {});
  }, [view, data, subjectId, chapterId]);

  if (error || work.error)
    return (
      <p role="alert">
        {error || work.error} <button onClick={() => location.reload()}>Retry</button>
      </p>
    );
  if (!data) return <p>Opening your books…</p>;

  const sub = data.subjects.find((s) => s.id === subjectId);
  const ch = sub?.chapters.find((c) => c.id === chapterId);
  const lv = data.last_visit ?? null;
  const next = work.data?.assigned_assessments.find((x) => !["submitted", "graded", "released"].includes(x.attempt_status));

  if (view === "news")
    return (
      <>
        <h1>Announcements</h1>
        {work.data?.announcements.map((n, i) => (
          <article className="tile" key={i}>
            <small>{n.classroom_name}</small>
            <h2>{n.title}</h2>
            <p>{n.body}</p>
          </article>
        ))}
        {!work.data?.announcements.length && <p>No announcements yet.</p>}
      </>
    );

  if (view === "notes")
    return (
      <>
        <h1>Teacher notes</h1>
        {notes.error && <p>{notes.error}</p>}
        {notes.data?.map((n) => (
          <a className="tile flex gap-3" href={"/api/reader/notes/" + n.id} key={n.id}>
            <ScrollText />{n.title}
          </a>
        ))}
        {!notes.data?.length && <p>No shared materials yet.</p>}
        <h2>Feedback</h2>
        {work.data?.teacher_feedback.map((n, i) => (
          <article key={i} className="tile">
            <strong>{n.faculty_name}</strong>
            <p>{n.message}</p>
          </article>
        ))}
      </>
    );

  if (view === "detail" || view === "reader") {
    if (!sub || (view === "reader" && !ch))
      return (
        <p>
          That lesson is unavailable. <Link href="/subjects">View subjects</Link>
        </p>
      );
    const name = nameOf(sub.id);
    if (ch && view === "reader")
      return (
        <>
          <Link className="crumb" href={"/subjects/" + sub.id}>
            {name}　 /　 Chapter {ch.number}
          </Link>
          <h1>{ch.title}</h1>
          {ch.illustrated ? (
            <Reader key={ch.id} cid={ch.id} subject={sub.id} />
          ) : (
            <>
              <div className="row">
                <a target="_blank" rel="noreferrer" className="primary" href={"/api/reader/book/" + sub.id + "/" + ch.id}>
                  Open textbook
                </a>
                <button className="goldline" onClick={() => open(sub.id, ch.id)}>
                  Ask {name}
                </button>
              </div>
              <small>Textbook reading · Illustrated edition not yet planned for this chapter</small>
              {ch.ready && <iframe title={ch.title} className="pdf" src={"/api/reader/book/" + sub.id + "/" + ch.id} />}
            </>
          )}
        </>
      );
    return (
      <>
        <Link href="/subjects" className="crumb">Subjects　 /　 {name}</Link>
        <div className="directory">
          <div
            className={"cover " + sub.id + "-cover"}
            style={{ backgroundImage: "linear-gradient(transparent 42%,#08101f 96%),url(" + artFor(sub.id) + ")" }}
          >
            <h1>{name}</h1>
            <p>Standard IV · {sub.chapters.length} chapters</p>
            <button className="primary" onClick={() => open(sub.id)}>
              <Sparkles size={16} /> Ask {name}
            </button>
          </div>
          <section className="booklist">
            <h2>
              Chapters <small>({sub.chapters.length})</small>
            </h2>
            {sub.chapters.map((c) => {
              const statusText = !c.ready
                ? "Source pending"
                : c.pct >= 100
                ? "Completed"
                : c.pct > 0
                ? `${c.pct}% in progress`
                : c.illustrated
                ? (sub.id === "history" ? "Illustrated story · Not started" : "Interactive lesson · Not started")
                : "Textbook available";
              return (
                <Link key={c.id} className={"chapter " + (c.id === lv?.chapter_id ? "current" : "")} href={pathFor(sub.id, c.id)}>
                  <b>{c.number}</b>
                  {c.thumb ? <span className="mini" style={{ backgroundImage: "url(" + c.thumb + ")" }} /> : <LibraryBig size={24} />}
                  <div>
                    <strong>{c.title}</strong>
                    <small>{statusText}</small>
                    {c.pct > 0 && <Bar value={c.pct} />}
                  </div>
                  <span className="goldline push">
                    {c.pct > 0 ? "Resume" : "Open"}
                    <ChevronRight size={14} />
                  </span>
                </Link>
              );
            })}
          </section>
        </div>
      </>
    );
  }

  return (
    <>
      {view === "home" && (
        <>
          <h1>Welcome{lv ? " back" : ""}, {user?.display_name}!</h1>
          {lv ? (
            <section
              className="hero"
              style={{ "--hero-art": `url(${artFor(lv.subject_id)})` } as CSSProperties}
            >
              <h3>Continue learning</h3>
              <h2>{nameOf(lv.subject_id)} · {lv.title}</h2>
              <small>Lesson progress · {lv.pct}%</small>
              <Bar value={lv.pct} />
              <div className="row">
                <Link className="primary" href={pathFor(lv.subject_id, lv.chapter_id)}>
                  <Play size={15} fill="currentColor" />
                  {lv.pct >= 100 ? "Review lesson" : "Continue lesson"}
                </Link>
                <Link className="goldline" href={"/subjects/" + lv.subject_id}>
                  Browse {nameOf(lv.subject_id)}
                </Link>
              </div>
            </section>
          ) : (
            <section
              className="hero"
              style={{ "--hero-art": "url(/learning/history.webp)" } as CSSProperties}
            >
              <h3>Standard IV Learning Library</h3>
              <h2>Choose any subject below to start exploring</h2>
              <small>No recent lesson yet — your progress saves automatically as you learn.</small>
              <div className="row" style={{ marginTop: 16 }}>
                <Link className="primary" href="/subjects">
                  <BookOpen size={15} /> Explore subjects
                </Link>
              </div>
            </section>
          )}
        </>
      )}
      <h2>{view === "home" ? "Your subjects" : "Standard IV · Subjects"}</h2>
      <div className="shelf">
        {data.subjects.map((s) => (
          <Link key={s.id} href={"/subjects/" + s.id} className="book">
            <div style={{ backgroundImage: "url(" + artFor(s.id) + ")" }} />
            <section>
              <strong>{nameOf(s.id)}<ChevronRight size={18} /></strong>
              <small>{s.chapters.length} chapters · {s.pct}%</small>
              <Bar value={s.pct} />
            </section>
          </Link>
        ))}
      </div>
      {next && (
        <Link href={"/student/assessments/" + next.assessment_id} className="row tile">
          <ClipboardList />
          <div>
            <small>Assigned work · {next.duration_minutes} minutes</small>
            <strong>{next.title}</strong>
          </div>
          <span className="goldline push">View details</span>
        </Link>
      )}
    </>
  );
}
