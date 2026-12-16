import Link from "next/link";
import { notFound } from "next/navigation";

type Opening = {
  title: string;
  name_verified?: boolean | null;
  board_slug?: string;
  company: string;
  location: string;
  description: string;
  last_seen: string | null;
  employer_url: string | null;
};

export default async function OpeningPage(
  { searchParams }: { searchParams: Promise<{ company?: string; job_id?: string }> },
) {
  const { company, job_id } = await searchParams;
  if (typeof company !== "string" || typeof job_id !== "string" ||
      !company || !job_id || company.length > 200 || job_id.length > 256) notFound();
  let opening: Opening | null = null;
  let missing = false;
  try {
    const endpoint = new URL("/api/v1/openings/detail", process.env.CAREER_API_ORIGIN || "http://127.0.0.1:8000");
    endpoint.search = new URLSearchParams({ company, job_id }).toString();
    const response = await fetch(endpoint, { cache: "no-store", signal: AbortSignal.timeout(8000) });
    missing = response.status === 404;
    if (response.ok) opening = await response.json();
  } catch {
    // The recovery view stays on the same origin.
  }
  if (missing) notFound();
  if (!opening) return <main id="main" className="review-sheet"><Link href="/openings">Back to openings</Link><p role="alert">Could not load this opening.</p></main>;
  return (
    <main id="main" className="review-sheet">
      <Link href="/openings">Back to openings</Link>
      <h1>{opening.title}</h1>
      <p>{opening.name_verified === false ? (opening.board_slug || "Unknown") + " (name unverified)" : opening.company} · {opening.location || "Location unspecified"}</p>
      {opening.last_seen && <p>Last seen in employer feed {opening.last_seen}</p>}
      {opening.employer_url && <p><a href={opening.employer_url} rel="noopener noreferrer">View employer listing</a></p>}
      <p><Link href={"/studio/job?"+new URLSearchParams({company,jid:job_id})}>Save, practice or prepare application</Link></p><h2>Job description</h2>
      <p className="prewrap">{opening.description || "No description available."}</p>
    </main>
  );
}
