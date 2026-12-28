"use client";
import {useState,useEffect} from "react";
import {BookOpen,GraduationCap,School} from "lucide-react";
import {useRouter} from "next/navigation";
import {useAuth} from "@/components/auth/AuthContext";
export default function Login(){
 const {login,user}=useAuth(),router=useRouter();
 const [portal,set]=useState<"faculty"|"student">("student"),[name,N]=useState(""),[pass,P]=useState(""),[demo,D]=useState(false),[busy,B]=useState(false),[error,E]=useState("");
 useEffect(()=>{fetch("/api/auth/demo-config").then(r=>r.json()).then(d=>D(Boolean(d.demo_mode))).catch(()=>E("Check the local server."));if(location.search.includes("portal=faculty"))queueMicrotask(()=>set("faculty"))},[]);
 useEffect(()=>{if(user)router.replace(user.role==="student"?"/student/dashboard":"/faculty")},[user,router]);
 return <main className="vv login"><form className="tile" onSubmit={async e=>{e.preventDefault();B(true);try{await login(name,pass,portal)}catch(err){E(String(err))}finally{B(false)}}}>
 <h1 className="row"><BookOpen/> VidyaVerse</h1><small>Maharashtra State Board · Standard IV</small>
 <div className="row">{(["student","faculty"] as const).map(r=><button type="button" className={r===portal?"primary":"goldline"} key={r} onClick={()=>{set(r);N("");P("");E("")}}>{r==="student"?<GraduationCap/>:<School/>}{r==="student"?"Student":"Faculty"}</button>)}</div>
 <label>Username<input required autoComplete="username" value={name} onChange={e=>N(e.target.value)}/></label>
 <label>Password<input required type="password" autoComplete="current-password" value={pass} onChange={e=>P(e.target.value)}/></label>
 {error&&<p role="alert">{error}</p>}
 <button className="primary" disabled={busy} type="submit">{busy?"Signing in…":"Sign in"}</button>
 {demo&&<button className="goldline" type="button" onClick={()=>{N(portal);P(portal==="student"?"Student@123":"Faculty@123")}}>Use Demo Account</button>}</form></main>
}
