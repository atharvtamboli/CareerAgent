import Link from "next/link";
import { privateList } from "../../lib/private-list";

type Application = {title:string; company:string; status:string; detail:string};
type Page = {items:Application[]; next_cursor:string|null};
export const metadata = {title:"Applications | CareerAgent"};

export default async function Tracker({searchParams}:{searchParams:Promise<{before?:string}>}) {
  const {before} = await searchParams;
  const result = await privateList<Page>("applications",before);
  return <main id="main"><h1>My applications</h1>
    {result.state === "signedOut" && <p><a href="/account">Sign in to view your applications</a></p>}
    {result.state === "failed" && <p role="alert">Applications could not load. <a href="/tracker">Reload tracker</a></p>}
    {result.state === "ready" && <>
      <ul>{result.data.items.map(item=><li key={item.detail}><small>{item.company} · {item.status}</small>
        <h2><a href={item.detail}>{item.title}</a></h2></li>)}</ul>
      {result.data.items.length === 0 && <p>{before ? "No older applications." : "Choose Prepare application on a job to start your first application kit."} <Link href="/matches">Find opportunities</Link></p>}
      {result.data.next_cursor && <Link href={{pathname:"/tracker",query:{before:result.data.next_cursor}}}>Older applications</Link>}
      {before && <p><Link href="/tracker">Latest applications</Link></p>}
    </>}
  </main>;
}
