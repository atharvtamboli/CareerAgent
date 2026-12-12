"use client";
import {useEffect, useState} from "react";
import Link from "next/link";

type Mode = "profile" | "review" | "excluded";
type Job = {
  detail:string; company:string; title:string; location:string; skills:string[];
  requirements:{id:string;message:string}[];
};
type Matches = {confirmed:boolean;items:Job[];total:number;page:number;pages:number};
type Result = {kind:"ready"; data:Matches} | {kind:"loading"|"signedOut"|"failed"};
const tabs:Record<Mode,string> = {profile:"Recommended",review:"Needs review",excluded:"Excluded"};

export default function MatchesPage() {
  const [filter,setFilter] = useState<{mode:Mode;page:number}>({mode:"profile",page:1});
  const [result,setResult] = useState<Result>({kind:"loading"});
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const query = new URLSearchParams({mode:filter.mode,page:String(filter.page)});
        const response = await fetch("/api/v1/me/matches?"+query,{signal:controller.signal, cache:"no-store"});
        if(response.status===401) {setResult({kind:"signedOut"});return;}
        if(!response.ok) throw Error();
        const data:Matches=await response.json();
        if(!controller.signal.aborted) setResult({kind:"ready",data});
      } catch {if(!controller.signal.aborted) setResult({kind:"failed"});}
    }
    void load();
    return () => controller.abort();
  },[filter]);
  function show(mode:Mode,page:number) {
    setResult({kind:"loading"});
    setFilter({mode,page});
  }
  return <main id="main"><h1>My matches</h1>
    <p><a href="/profile">Edit profile</a> · <a href="/openings">All filters</a></p>
    <nav aria-label="Eligibility filters">{(Object.keys(tabs) as Mode[]).map(mode=><button key={mode} aria-pressed={mode===filter.mode} onClick={()=>show(mode,1)}>{tabs[mode]}</button>)}</nav>
    {result.kind==="loading" && <p role="status">Finding your opportunities…</p>}
    {result.kind==="signedOut" && <p><a href="/account">Sign in to see your matches</a></p>}
    {result.kind==="failed" && <p role="alert">Matches could not load. <button onClick={()=>show(filter.mode,filter.page)}>Try again</button></p>}
    {result.kind==="ready" && (!result.data.confirmed ? <p><a href="/profile">Confirm your profile</a> to see personalized results.</p> :
      <><p role="status">{result.data.total} employer openings in this view</p>
      {!result.data.items.length && <p>No roles in this view. <Link href="/openings">Explore all openings</Link></p>}<ul>{result.data.items.map(job=><li key={job.detail}><small>{job.company}</small><h2><a href={job.detail}>{job.title}</a></h2><p>{job.location}</p>
        {job.skills.length>0 && <p>Matched skills · {job.skills.join(", ")}</p>}
        {job.requirements.length>0 && <details><summary>Eligibility evidence</summary><ul>{job.requirements.map((r,i)=><li key={r.id+i}>{r.message}</li>)}</ul></details>}</li>)}</ul>
      {result.data.page>1 && <button onClick={()=>show(filter.mode,result.data.page-1)}>Previous</button>}
      {result.data.page<result.data.pages && <button onClick={()=>show(filter.mode,result.data.page+1)}>Next</button>}</>)}
    </main>;
}

