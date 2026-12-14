"use client";
import {useState,useEffect,useRef} from "react";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {Dashboard} from "@/components/Dashboard";
import type {CareerData,SkillState} from "@/lib/types";
type Answers=Record<string,SkillState>;
type Journey=CareerData & {saved:string[],progress:{answers?:Answers,done?:string[]}};
export default function Matches(){
 const router=useRouter();
 const [data,setData]=useState<Journey>();
 const [saved,save]=useState<string[]>([]);
 const [answers,answer]=useState<Answers>({});
 const [done,complete]=useState<string[]>([]);
 const [target,setTarget]=useState("");
 const [budget,setBudget]=useState(2);
 const [error,setError]=useState("");
 const queue=useRef(Promise.resolve());
 useEffect(()=>{
 const c=new AbortController();
 fetch("/rest/me/journey",{cache:"no-store",signal:c.signal}).then(async r=>{
 if(!r.ok)throw new Error(r.status===401?"Sign in to view your matches.":r.status===409?"Confirm your profile first.":"Workspace unavailable.");
 const d:Journey=await r.json();
 if(c.signal.aborted)return;
 setData(d);save(d.saved);answer(d.progress.answers||{});complete(d.progress.done||[]);setTarget(d.plans[0]?.jobId||"");
 }).catch(e=>{if(!c.signal.aborted)setError(e.message)});
 return ()=>c.abort()
 },[]);
 function persist(path:string,body:unknown){
 queue.current=queue.current.then(async()=>{
 const r=await fetch("/rest/me/"+path,{method:"PUT",headers:{"Content-Type":"application/json","X-Career-Request":"1"},body:JSON.stringify(body)});
 if(!r.ok)throw new Error();
 }).catch(()=>setError("Change could not be saved. Reload before continuing."));
 }
 return <><div className="career-nav"><Link href="/studio/matches?bucket=excluded">Excluded roles</Link><Link href="/studio/roles">Saved and dismissed</Link><Link href="/studio/alerts">In-app alerts</Link></div>
 {error&&<p className="review-sheet" role="alert">{error} <Link href="/account">Account</Link> · <Link href="/profile">Profile</Link></p>}
 {!data&&!error&&<p role="status">Finding matches…</p>}
 {data&&<Dashboard live data={data} saved={saved} savedOnly={false} showAll={()=>router.push("/openings")}
 setSaved={value=>{
 const next=typeof value==="function"?value(saved):value;
 for(const key of new Set([...next,...saved]))if(next.includes(key)!==saved.includes(key)){
 const [company,job_id]=JSON.parse(key);
 persist("roles",{company,job_id,state:next.includes(key)?"saved":"clear"});
 }save(next)
 }}
 answers={answers} setAnswers={value=>{const next=typeof value==="function"?value(answers):value;answer(next);persist("progress",{answers:next,done})}}
 done={done} setDone={value=>{const next=typeof value==="function"?value(done):value;complete(next);persist("progress",{answers,done:next})}}
 target={target} setTarget={setTarget} budget={budget} setBudget={setBudget} reset={()=>router.push("/")}/>}</>
}
