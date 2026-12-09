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
  return <main id="main"><header>CareerAgent · <Link href="/matches">My opportunities</Link></header><h1>Find your next opportunity.</h1>
    <p>Explore employer listings and check the original requirements before applying.</p>
    <form action="/"><label htmlFor="q">Role, company or location</label><div><input id="q" name="q" defaultValue={q} maxLength={160}/><button>Search</button></div></form>
    {page ? <><ul>{page.items.map(job=><li key={JSON.stringify([job.company,job.id])}><small>{job.company}</small><h2><Link href={{pathname:"/opening",query:{company:job.company,job_id:job.id}}}>{job.title}</Link></h2><p>{job.location || "Location unspecified"}</p>{job.employer_url && <a href={job.employer_url} rel="noopener noreferrer">View employer listing</a>}</li>)}</ul>
      {!page.items.length && <p>No openings match this search. <Link href="/">Browse all openings</Link></p>}
      {page.next_cursor && <Link href={{pathname:"/",query:{q,cursor:page.next_cursor}}}>Next openings →</Link>}</> :
      <p role="alert">The catalogue could not load. <Link href={{pathname:"/",query:{q}}}>Try again</Link></p>}
  </main>;
}
