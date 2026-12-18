"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Item = { scene?:string; stage:string; question:string; choices:string[]; page?:number };
type Grade = {correct:boolean; explanation:string; visited:string[]};
const button = "rounded-xl border border-indigo-200 bg-white text-indigo-900 px-3 py-2 hover:bg-indigo-100 disabled:opacity-60";
const post = (body:unknown) => ({method:"POST",body:JSON.stringify(body)});

export default function Revision({chapterId,subjectId}:{chapterId:string;subjectId:string}) {
  const url="/api/student/revision/"+encodeURIComponent(chapterId);
  const [terms,setTerms]=useState<Record<string,unknown>[]>([]);
  useEffect(()=>{
    let active=true;
    api.getGlossary(subjectId,chapterId).then(t=>{if(active)setTerms(t)}).catch(()=>{if(active)setTerms([])});
    return ()=>{active=false};
  },[subjectId,chapterId]);
  const [items,setItems]=useState<Item[]>([]);
  const [done,setDone]=useState<string[]>([]);
  const [misses,setMisses]=useState<string[]>([]);
  const [index,setIndex]=useState(0);
  const [grade,setGrade]=useState<Grade>();
  const [note,setNote]=useState("");
  const [busy,setBusy]=useState(false);
  useEffect(()=>{
    let active=true;
    api.request<{items:Item[];resume?:string;visited:string[]}>(url).then(r=>{
      if (!active) return;
      setItems(r.items);
      setDone(r.visited);
      const resume=r.items.findIndex(i=>i.stage===r.resume);
      setIndex(resume>=0?resume:Math.max(0,r.items.findIndex(i=>!r.visited.includes(i.stage))));
      if (!r.items.length) setNote("No revision questions available for these pages.");
    }).catch(e=>setNote(String(e)));
    return ()=>{active=false};
  },[url]);
  const item=items[index];
  async function answer(choice:string){
    setBusy(true);
    try {
      const result=await api.request<Grade>(url,post({stage:item.stage,choice}));
      if(!result.correct)setMisses(prev=>[...prev,choice]);
      setGrade(result);
      setDone(result.visited);
      setNote("");
    } catch(e){setNote(String(e))} finally {setBusy(false)}
  }
  return <div className="space-y-3 py-3 text-sm text-slate-800">
    {item && <>
      <p className="text-indigo-800 font-semibold">{done.length} of {items.length} solved · Question {index+1}
        {item.page ? " · Complete the textbook passage · PDF page "+item.page : ""}</p>
      <progress className="w-full accent-indigo-600" max={items.length} value={done.length}/>
      <div className="flex flex-wrap gap-2" aria-label="Lesson steps">{items.map((step,n)=><button key={step.stage} disabled={busy} aria-current={index===n?"step":undefined}
        onClick={()=>{setGrade(undefined);setIndex(n);setMisses([]);setNote("")}}
        className={"rounded-full px-3 py-2 font-semibold "+(index===n?"bg-indigo-700 text-white":done.includes(step.stage)?"bg-emerald-100 text-emerald-900":"bg-white border")}>{done.includes(step.stage)?"✓ ":""}{n+1}</button>)}</div>
      {item.scene && <blockquote className="border-l-4 border-teal-500 bg-white rounded-r-xl p-3 leading-6">{item.scene}</blockquote>}
      <p className="leading-7 font-medium">{item.question}</p>
      <div className="flex gap-2 flex-wrap">{item.choices.map(c=><button key={c} className={button} disabled={busy || grade?.correct || misses.includes(c)} onClick={()=>answer(c)}>{c}</button>)}</div>
      {grade && <div className="space-y-2">
        <p role="status"><strong>{grade.correct?"Correct. ":"Try again. "}</strong>{grade.explanation}</p>
        <div className="flex gap-2 flex-wrap">
          <button className={button} onClick={async()=>{
            try {
              await api.request("/api/student/flashcards",post({subject_id:subjectId,chapter_id:chapterId,term:item.question.slice(0,200),definition:grade.explanation}));
              setNote("Saved for review on your dashboard.");
            } catch(e){setNote(String(e))}
          }}>Save flashcard</button>
          <button className={button} onClick={()=>{const next=items.findIndex((v,n)=>n>index&&!done.includes(v.stage));
            const revisit=items.findIndex(v=>!done.includes(v.stage));
            setIndex(next>=0?next:revisit>=0?revisit:(index+1)%items.length);setMisses([]);setGrade(undefined);setNote("")}}>{done.length===items.length?"Review again":"Next question"}</button>
        </div>
      </div>}
    </>}
    <p aria-live="polite">{note}</p>
    {terms.length>0 && <details>
      <summary className="cursor-pointer font-bold">Glossary · {terms.length} terms</summary>
      {terms.map(t=><details className="p-2 border-b" key={String(t.term_id)}>
        <summary className="cursor-pointer">{String(t.term)}</summary>
        <p>{String(t.definition)}</p>
        <button className={button} onClick={async()=>{
          try{
            await api.request("/api/student/flashcards",post({subject_id:subjectId,chapter_id:chapterId,term:t.term,definition:t.definition}));
            setNote("Saved for review on your dashboard.");
          }catch(e){setNote(String(e))}
        }}>Save term</button>
      </details>)}
    </details>}
    {subjectId==="mathematics" && <Recall/>}
  </div>
}

function Recall(){
  const [pair,setPair]=useState([1,1]);
  const [operation,setOperation]=useState("multiply");
  const [feedback,setFeedback]=useState("");
  const [answer,setAnswer]=useState("");
  const [a,b]=pair;
  function next(){
    setPair([1+Math.floor(Math.random()*12),[2,4,5,10,20][Math.floor(Math.random()*5)]]);
    setAnswer("");setFeedback("");
  }
  return <details onToggle={e=>{if(e.currentTarget.open)next()}}>
    <summary className="font-bold cursor-pointer">Number practice</summary>
    <form className="flex flex-wrap gap-2 items-center py-2" onSubmit={async e=>{
      e.preventDefault();
      try{
        const r=await api.request<Grade>("/api/student/recall",post({a,b,operation,answer}));
        setFeedback((r.correct?"Correct. ":"Try again. ")+r.explanation);
      }catch(err){setFeedback(String(err))}
    }}>
      <select className={button} aria-label="Practice type" value={operation} onChange={e=>{setOperation(e.target.value);next()}}>
        <option value="multiply">Tables</option><option value="decimal">Decimals</option>
        <option value="percent">Percentages</option><option value="compare">Compare with 1</option>
      </select>
      <strong>{a} {operation==="multiply"?"×":"/"} {b} {operation==="compare"?"<, = or > 1?":"="}</strong>
      <input required aria-label="Your answer" className="p-2 border rounded w-24" value={answer} onChange={e=>setAnswer(e.target.value)}/>
      <button className={button}>Check</button><button type="button" className={button} onClick={next}>Another</button>
    </form>
    <p role="status">{feedback}</p>
  </details>
}
