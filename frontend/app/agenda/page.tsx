import { privateList } from "../../lib/private-list";
type Event = {id:string;date:string;title:string;detail:string};
export const metadata = {title:"Calendar | CareerAgent"};
export default async function Agenda() {
  const result = await privateList<{items:Event[]}>("calendar");
  return <main id="main"><h1>My calendar</h1>
    {result.state === "signedOut" && <p><a href="/account">Sign in to see your calendar</a></p>}
    {result.state === "failed" && <p role="alert">Calendar could not load. <a href="/agenda">Try again</a></p>}
    {result.state === "ready" && <><p>Reminders and deadlines are all-day. <a href="/calendar.ics">Download calendar</a></p>
      {result.data.items.length ? <ol>{result.data.items.map(event=><li key={event.id}>
        <time dateTime={event.date}>{event.date}</time><h2><a href={event.detail}>{event.title}</a></h2>
      </li>)}</ol> : <p>No dates yet. Set a reminder on a job or add a follow-up to an application.</p>}
    </>}
  </main>;
}
