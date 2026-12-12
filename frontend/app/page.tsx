import Link from "next/link";
type Job = {company:string; id:string; title:string; location:string; employer_url:string|null};
type Page = {items:Job[]; next_cursor:string|null};

export default async function Opportunities({searchParams}:{searchParams:Promise<{q?:string;cursor?:string}>}) {
  const {q="",cursor=""} = await searchParams;
  const params = new URLSearchParams({q,cursor});
  let page:Page|null = null;
  try {
    const endpoint = new URL("/api/v1/openings",process.env.CAREER_API_ORIGIN || "http://127.0.0.1:8000");
    endpoint.search=params.toString();
    const response=await fetch(endpoint,{cache:"no-store",signal:AbortSignal.timeout(8000)});
    if(response.ok) page=await response.json();
  } catch { /* Render the recovery action below. */ }
  const visible=page?.items.filter(j=>j.employer_url);
  return <main id="main" className="explore">
    <section className="intro">
      <svg viewBox="0 0 540 300" className="landscape" aria-hidden="true">
        <circle cx="349" cy="103" r="58" fill="#fa8758"/>
        {Array.from({length:38},(_,i)=><path key={i} d={`M0 ${210+i*2} C176 ${310-i*5} 310 ${-80+i*9} 550 ${158+i*3}`} fill="none" stroke="#245744" strokeWidth="1.1"/>)}
      </svg>
      <h1>Find your <em>next role.</em></h1>
      <p>Internships and early career jobs, straight from employers.</p>
      <form action="/" role="search"><label className="sr-only" htmlFor="q">Role, company or location</label>
        <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
        <input id="q" name="q" defaultValue={q} maxLength={160} placeholder="Role, company or location"/><button>Search</button>
      </form>
    </section>
    <div className="sectionHead"><h2>{q ? "Results for “"+q+"”" : "Open roles"}</h2>
    <a href={"/openings?mode=all&q="+encodeURIComponent(q)}>All filters <span aria-hidden="true">↗</span></a></div>
    {page ? <><ul>{visible?.map(job=><li key={JSON.stringify([job.company,job.id])} className="opening">
       <span aria-hidden="true" className="monogram">{job.company.slice(0,1)}</span>
       <div><small>{job.company}</small><h3>{job.title}</h3></div>
       <p>{job.location || "Location unspecified"}</p>
       <a href={job.employer_url!} rel="noopener noreferrer" aria-label={"View role "+job.title+" at "+job.company}>View role <span aria-hidden="true">↗</span></a>
    </li>)}</ul>
    {!visible?.length && <p role="status">{q?"No roles found. Try a shorter search.":"No employer links available on this page."} {q && <Link href="/">Clear search</Link>}</p>}
    {page.next_cursor && <Link className="next" href={{pathname:"/",query:{q,cursor:page.next_cursor}}}>Next openings →</Link>}</> :
    <p role="alert">Openings are temporarily unavailable. <a href={"/?q="+encodeURIComponent(q)}>Try again</a></p>}
  </main>;
}

