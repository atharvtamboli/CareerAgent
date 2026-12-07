import Link from "next/link";
import { privateList } from "../../lib/private-list";

type Plan = {
  title: string; company: string; detail: string; hours: number;
  total: number; completed: number; next_due: string | null;
};
type Plans = {items: Plan[]; next_cursor: string | null};
export const metadata = {title: "Career coach | CareerAgent"};

export default async function Practice({searchParams}:{searchParams:Promise<{before?:string}>}) {
  const {before} = await searchParams;
  const result = await privateList<Plans>("learning-plans", before);
  return <main id="main">
    <h1>Career coach</h1>
    {result.state === "signedOut" && <p><a href="/account">Sign in to see your practice plans</a></p>}
    {result.state === "failed" && <p role="alert">Your plans could not load. <a href="/practice">Reload plans</a></p>}
    {result.state === "ready" && <>
      <p><Link href="/openings">Choose a role to prepare for</Link></p>
      <ul>{result.data.items.map(plan => <li key={plan.detail}>
        <small>{plan.company}</small><h2><a href={plan.detail}>{plan.title}</a></h2>
        <p>{plan.completed} of {plan.total} tasks complete · {plan.hours} hours per week</p>
        {plan.next_due && <p>Next task due <time dateTime={plan.next_due}>{plan.next_due}</time></p>}
      </li>)}</ul>
      {!result.data.items.length && <p>{before ? "No older plans." : "Open a job and select Prepare for this role to create your first practice plan."}</p>}
      {result.data.next_cursor && <Link href={{pathname:"/practice",query:{before:result.data.next_cursor}}}>Older plans</Link>}
      {before && <p><Link href="/practice">Latest plans</Link></p>}
    </>}
  </main>;
}
