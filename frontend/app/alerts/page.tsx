"use client";

import Link from "next/link";
import { useEffect, useState, useRef } from "react";
import type { LiveJob } from "@/lib/live-client";

type Listing = LiveJob & { posted_at: string | null };
type Feed = { jobs: Listing[]; companies: string[]; careers?: Record<string, string[]>; unavailable: string[]; checked_at: string };
const initial = { companies: [] as string[], role: "", location: "", college: "", early: false, days: "1", auto: false };
type Preferences = typeof initial;


function matches(job: Listing, p: Preferences, now: number) {
  const age = job.posted_at ? now - Date.parse(job.posted_at) : NaN;
  return (!p.companies.length || p.companies.includes(job.company))
    && job.title.toLowerCase().includes(p.role.trim().toLowerCase())
    && job.location.toLowerCase().includes(p.location.trim().toLowerCase())
    && (!p.early || job.early_career)
    && (p.days === "all" || (age >= 0 && age <= Number(p.days) * 86400000));
}

function people(company: string, term: string) {
  return "https://www.linkedin.com/search/results/people/?" + new URLSearchParams({ keywords: company + " " + term });
}

export default function Alerts() {
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const [companyQuery, setCompanyQuery] = useState("");
  const [directory, setDirectory] = useState<Record<string, string[]>>({});
  const [feed, setFeed] = useState<Feed>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [history, setHistory] = useState<Listing[]>([]);
  const [historyMode, setHistoryMode] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [limit, setLimit] = useState(25);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/rest/jobs/directory", { signal: controller.signal })
      .then(response => response.ok ? response.json() : {})
      .then(setDirectory).catch(() => {});
    fetch("/rest/me/watch",{signal:controller.signal,cache:"no-store"}).then(async r=>{
      if(!r.ok)throw new Error();
      setPrefs({...initial,...await r.json()});
    }).catch(()=>{if(!controller.signal.aborted){setPrefs(initial);setNotice("Sign in to save your watchlist and receive alerts.")}});
    return ()=>controller.abort();
  }, []);
  const queue=useRef(Promise.resolve());

  const ready = prefs !== null;
  const auto = prefs?.auto ?? false;
  useEffect(() => {
    if (!ready) return;
    const controller = new AbortController();
    async function check(background: boolean) {
      try {
        const response = await fetch("/rest/jobs/feed", {
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(150000)]), cache: "no-store",
        });
        if (!response.ok) throw new Error();
        const next: Feed = await response.json();
        if (controller.signal.aborted) return;
        setFeed(next);
        setError("");
        const history=await fetch("/rest/me/watch/history",{signal:controller.signal,cache:"no-store"});
        if(history.ok)setHistory(await history.json());
        if(background && auto && "Notification" in window && Notification.permission==="granted"){
          const response=await fetch("/rest/me/watch/claim",{method:"POST",headers:{"X-Career-Request":"1"},signal:controller.signal});
          if(response.ok){
            const {count}=await response.json();
            if(count>0)new Notification("JobBloom",{body:count+" new matching opening(s)"});
          }
        }
      } catch {
        if (!controller.signal.aborted) setError("Couldn’t refresh alerts. Check that the local JobBloom API is running, then try again.");
      }
    }
    void check(false);
    const timer = auto ? window.setInterval(() => void check(true), 30 * 60 * 1000) : undefined;
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [auto, ready, refresh]);

  function update(change: Partial<Preferences>) {
    const next = { ...initial, ...prefs, ...change };
    setPrefs(next);
    setLimit(25);
    queue.current=queue.current.then(async()=>{
      const response=await fetch("/rest/me/watch",{method:"PUT",headers:{"X-Career-Request":"1","Content-Type":"application/json"},body:JSON.stringify(next)});
      if(!response.ok)throw new Error();
    }).catch(()=>setNotice("Watchlist not saved. Check your sign-in and try again."));
  }

  const jobs = historyMode ? history : (feed?.jobs || []).filter(job => matches(job, prefs || initial, Date.parse(feed!.checked_at)))
    .sort((a,b) => (Date.parse(b.posted_at || "") || 0) - (Date.parse(a.posted_at || "") || 0));
  const careers = feed?.careers || directory;
  const employers = Object.keys(careers).length ? Object.keys(careers) : feed?.companies || [];
  const visibleEmployers = employers.filter(name => name.toLowerCase().includes(companyQuery.trim().toLowerCase()));
  const inputStyle = "block w-full rounded border p-2 bg-white";
  return <main id="main" className="dashboard live-results">
    <Link href="/">← JobBloom home</Link>
    <h1>Job alerts</h1>
    <details className="my-3"><summary>Phone and background alerts</summary>
      <p>In-app alerts run in the worker. Desktop checks require this tab to stay open. For optional phone alerts, see the local companion setup in the README. Desktop and phone share one notification per match.</p>
    </details>
    {prefs && <section className="sheet grid gap-3 my-4">
      <fieldset><legend>Company watchlist</legend>
        <label className="block">Find a company
          <input className={inputStyle} type="search" placeholder="e.g. Amazon, NVIDIA or TCS"
            value={companyQuery} onChange={e => setCompanyQuery(e.target.value)} />
        </label>
        <p>{prefs.companies.length ? "Watching " + prefs.companies.join(", ") : "Searching all connected boards"} · {employers.length} companies in directory</p>
        {prefs.companies.length > 0 && <button className="action" onClick={() => update({companies: []})}>Search all companies</button>}
        <div className="max-h-48 overflow-y-auto">
          {visibleEmployers.map(company => <div className="flex flex-wrap items-center gap-2" key={company}>
            {feed?.companies.includes(company) ? <label>
              <input type="checkbox" checked={prefs.companies.includes(company)} onChange={e => update({
                companies: e.target.checked ? [...prefs.companies, company] : prefs.companies.filter(c => c !== company),
              })}/> {company}</label> : <span>{company}{feed && " · Careers page only"}</span>}
            {careers[company]?.map((url, i) => <a className="underline" key={url} href={url} target="_blank" rel="noreferrer"
              aria-label={company + " careers " + (i+1)}>Careers{i ? " " + (i+1) : ""}</a>)}
          </div>)}
          {employers.length > 0 && !visibleEmployers.length && <p>
            No company by that name in this directory.{" "}
            <a className="underline" href={"https://www.linkedin.com/jobs/search/?" + new URLSearchParams({keywords: companyQuery.trim()})}
              target="_blank" rel="noreferrer">Search LinkedIn Jobs for {companyQuery.trim()}</a>
          </p>}
        </div>
      </fieldset>
      <div className="grid gap-3 sm:grid-cols-3">
        {(["role","location","college"] as const).map(key => <label key={key}>
          {{ role:"Role keyword", location:"City or remote", college:"College for alumni search" }[key]}
          <input className={inputStyle} value={prefs[key]} onChange={e => update({ [key]: e.target.value })}/>
        </label>)}
      </div>
      <label>Posting date <select value={prefs.days} onChange={e => update({days:e.target.value})}>
        <option value="1">Last 24 hours</option><option value="7">Last 7 days</option><option value="all">All, including undated</option>
      </select></label>
      <label><input type="checkbox" checked={prefs.early} onChange={e => update({early:e.target.checked})}/> Internships and early-career titles</label>
      <label><input type="checkbox" checked={prefs.auto} onChange={e => update({auto:e.target.checked})}/> Check every 30 minutes while this page is open</label>
      {prefs.auto && <button className="action w-fit" onClick={async () => {
        try { setNotice("Notification permission: " + await Notification.requestPermission()); }
        catch { setNotice("Browser notifications unavailable. New matches appear here."); }
      }}>Enable desktop notifications</button>}
    </section>}
    <div className="flex flex-wrap gap-3"><button className="action" onClick={() => setRefresh(refresh + 1)}>Check now</button>
      <button className="action" onClick={() => {setHistoryMode(!historyMode); setLimit(25);}}>{historyMode ? "Show openings" : "Alert history"}</button></div>
    <p role="status">{error || notice || (feed ? "Last checked " + new Date(feed.checked_at).toLocaleString() : "Checking employer boards…")}</p>
    {!!feed?.unavailable.length && <p>Unavailable boards: {feed.unavailable.join(", ")}</p>}
    <h2>{historyMode ? "Alert history" : "Matching openings"} ({jobs.length})</h2>
    {!jobs.length && feed && <p>{historyMode ? "New matches appear here after automatic checks are enabled." : "Try a wider date range or clear a filter."}</p>}
    {jobs.slice(0,limit).map(job => <article key={job.url} className="job green">
      <h3>{job.title}</h3><p>{job.company} · {job.location} · {job.posted_at ? new Date(job.posted_at).toLocaleDateString() : "Posting date unavailable"}</p>
      <div className="flex flex-wrap items-center gap-4">
        <a className="action primary" href={job.url} target="_blank" rel="noreferrer">Apply on employer site</a>
        <a href={people(job.company,prefs?.role || job.title)} target="_blank" rel="noreferrer">People in this role</a>
        <a href={people(job.company,"recruiter")} target="_blank" rel="noreferrer">Recruiters</a>
        {prefs?.college.trim() && <a href={people(job.company,prefs.college)} target="_blank" rel="noreferrer">College alumni</a>}
      </div></article>)}
    {jobs.length > limit && <button className="action" onClick={() => setLimit(limit+25)}>Show more</button>}
  </main>;
}

