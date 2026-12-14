import { useState, type Dispatch, type SetStateAction } from "react";
import {
  ArrowRight,
  Backpack,
  Bookmark,
  BriefcaseBusiness,
  Check,
  ChevronRight,
  CircleCheckBig,
  CircleHelp,
  Flag,
  MapPin,
  Mountain,
  RotateCcw,
  Zap,
} from "lucide-react";
import type { CareerData, Job, SkillState, Tier } from "@/lib/types";
import { Panel } from "./Panel";
import { Roadmap } from "./Roadmap";

type Update<T> = Dispatch<SetStateAction<T>>;
type Props = {
  live?: boolean;
  data: CareerData;
  saved: string[];
  setSaved: Update<string[]>;
  savedOnly: boolean;
  showAll: () => void;
  answers: Record<string, SkillState>;
  setAnswers: Update<Record<string, SkillState>>;
  target: string;
  setTarget: Update<string>;
  budget: number;
  setBudget: Update<number>;
  done: string[];
  setDone: Update<string[]>;
  reset: () => void;
};
const groups = [
  { state: "known", title: "Skills you know", icon: CircleCheckBig },
  { state: "quick", title: "Quick upgrades", icon: Zap },
  { state: "long", title: "Skills to learn", icon: Mountain },
  { state: "unknown", title: "Needs confirmation", icon: CircleHelp },
] as const;
const tiers: Record<Tier, string> = {
  green: "Ready now",
  yellow: "Quick upgrade",
  red: "Stretch role",
  review: "Review eligibility",
};

function toggle(items: string[], item: string) {
  return items.includes(item) ? items.filter((x) => x !== item) : [...items, item];
}

export function Dashboard(props: Props) {
  const { data, saved, setSaved, savedOnly, showAll, answers, setAnswers, reset } = props;
  const [details, setDetails] = useState<Job>();
  const [applying, setApplying] = useState(false);
  const [skill, setSkill] = useState<string>();
  const jobs = data.jobs.filter((job) => !savedOnly || saved.includes(job.id));
  const activeSkill = data.skills.find((item) => item.name === skill);
  function inspect(job: Job, apply = false) {
    setDetails(job);
    setApplying(apply);
  }
  function jump(id: string) {
    setDetails(undefined);
    props.setTarget(id);
    requestAnimationFrame(() => {
      const map = document.getElementById("roadmap");
      map?.focus({ preventScroll: true });
      map?.scrollIntoView({
        block: "start",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
    });
  }
  function confirm(name: string, state?: SkillState) {
    const updated = { ...answers };
    if (state) updated[name] = state;
    else delete updated[name];
    setAnswers(updated);
    setSkill(undefined);
  }
  function evidence(name: string) {
    if (answers[name] === "known") return "Self-reported";
    if (answers[name] === "long") return "Selected for practice";
    return data.skills.find((s) => s.name === name)?.evidence;
  }
  function bookmark(job: Job) {
    const marked = saved.includes(job.id);
    return (
      <button
        className="icon-button"
        aria-pressed={marked}
        aria-label={(marked ? "Unsave " : "Save ") + job.title}
        onClick={() => setSaved(toggle(saved, job.id))}
      >
        <Bookmark fill={marked ? "#ffce52" : "none"} size={21} />
      </button>
    );
  }
  function actions(job: Job) {
    if(props.live){
      const [company,jid]=JSON.parse(job.id);
      return <div className="actions">{data.plans.some(p=>p.jobId===job.id)&&<button className="action" onClick={()=>jump(job.id)}>View plan</button>}<a className="action primary" href={"/studio/job?"+new URLSearchParams({company,jid})}>Application kit</a></div>;
    }
    return (
      <div className="actions">
        {job.tier === "yellow" && (
          <button className="action" onClick={() => jump(job.id)}>
            View plan
          </button>
        )}
        {job.tier === "red" && (
          <button className="action primary" onClick={() => jump(job.id)}>
            View roadmap <ArrowRight size={16} />
          </button>
        )}
        {(job.tier === "green" || job.tier === "yellow" || details === job) && (
          <button className="action primary" onClick={() => inspect(job, true)}>
            Apply now <ArrowRight size={16} />
          </button>
        )}
      </div>
    );
  }
  return (
    <main id="main" className="dashboard">
      <div className="dash-intro">
        <div className="welcome">
          <i aria-hidden="true" />
          <div>
            <h1>{savedOnly ? "Saved opportunities" : "Welcome, explorer!"}</h1>
            <p>{props.live ? "Confirmed profile · Employer listings" : "Synthetic profile and jobs · Session only"}</p>
          </div>
        </div>
        <button className="action" onClick={reset}>
          <RotateCcw size={17} /> Change resume
        </button>
      </div>
      <div className="columns">
        <aside className="sheet inventory">
          <h2>
            <Backpack /> Skill inventory
          </h2>
          {groups.map(({ state, title, icon: Icon }) => {
            const items = data.skills.filter((item) => (answers[item.name] ?? item.state) === state);
            return (
              <section key={state}>
                <h3>
                  <Icon size={19} />
                  {title}
                </h3>
                <div className="flex flex-wrap gap-2">
                  {items.map((item) => (
                    <button
                      key={item.name}
                      className={"tile " + state}
                      aria-expanded={skill === item.name}
                      onClick={() => setSkill(item.name === skill ? undefined : item.name)}
                    >
                      {item.name}
                      <ChevronRight size={14} />
                    </button>
                  ))}
                </div>
                {!items.length && <p>All reviewed.</p>}
                {items.some((item) => item.name === skill) && activeSkill && (
                  <div className="skill-info">
                    <strong>{activeSkill.name}</strong>
                    <p>{evidence(activeSkill.name)}</p>
                    <p>
                      Used in{" "}
                      {data.jobs
                        .filter((j) =>
                          [...j.skills, ...j.required, ...j.preferred].includes(activeSkill.name),
                        )
                        .map((j) => j.title)
                        .join(", ")}
                    </p>
                    <div className="actions">
                      {state !== "known" && (
                        <button className="action" onClick={() => confirm(activeSkill.name, "known")}>
                          <Check size={15} /> I know this
                        </button>
                      )}
                      {state !== "long" && (
                        <button className="action" onClick={() => confirm(activeSkill.name, "long")}>
                          Learn
                        </button>
                      )}
                      {answers[activeSkill.name] && (
                        <button className="link" onClick={() => confirm(activeSkill.name)}>
                          Reset
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </section>
            );
          })}
          <p>Choose a skill to see evidence and related roles. Confirmations are self-reported.</p>
          <button className="action" onClick={() => jump(props.target)}>
            <Flag size={17} /> My roadmap
          </button>
        </aside>
        <section className="opportunities">
          <h2>
            <BriefcaseBusiness /> {savedOnly ? "Bookmarks" : "Your opportunities"}
          </h2>
          {!jobs.length && (
            <div className="sheet">
              <h3>{savedOnly?"No bookmarks yet":"No matching listings yet"}</h3>
              <p>{savedOnly?"Save a role to find it here.":"Check open roles or adjust your profile."}</p>
              <button className="action primary" onClick={showAll}>
                Explore jobs
              </button>
            </div>
          )}
          {jobs.map((job) => {
            const Icon = { green: CircleCheckBig, yellow: Zap, red: Mountain, review: CircleHelp }[
              job.tier
            ];
            return (
              <article className={"job " + job.tier} key={job.id}>
                <div className="flex justify-between items-center gap-2">
                  <span className="tier">
                    <Icon size={17} />
                    {tiers[job.tier]}
                  </span>
                  <small className="ml-auto">{job.freshness}</small>
                  {bookmark(job)}
                </div>
                <h3>{job.title}</h3>
                <div className="meta">
                  <b>{job.company}</b> · {job.type} <MapPin size={15} /> {job.location}
                </div>
                <p>{job.reason}</p>
                <div className="gaps">
                  <span>Practice suggestions · {job.required.join(", ") || "None"}</span>
                  <span>Preferred · {job.preferred.join(", ") || "None"}</span>
                  <span>
                    {job.eligibility === "review" ? "Eligibility unknown" : "Known criteria met"}
                  </span>
                </div>
                <div className="job-footer">
                  <button className="link" onClick={() => inspect(job)}>
                    Details <ChevronRight size={17} />
                  </button>
                  {actions(job)}
                </div>
              </article>
            );
          })}
        </section>
      </div>
      <Roadmap {...props} />
      {details && (
        <Panel
          key={applying ? "apply" : "detail"}
          title={applying ? "Demo application" : details.title}
          close={() => setDetails(undefined)}
        >
          <p className="eyebrow">{details.company} · {props.live?"Employer listing":"Synthetic role"}</p>
          {applying ? (
            <>
              <p>
                <b>{details.title}</b> is a fictional opening. No application or resume has been sent.
              </p>
              <p>
                Live opportunities will link to a verified employer page where you can review and submit
                your own application.
              </p>
              <button className="action" onClick={() => setDetails(undefined)}>
                Got it
              </button>
            </>
          ) : (
            <>
              <p>{details.description}</p>
              <h3>Sample evidence</h3>
              {details.skills.map((name) => (
                <p key={name}>
                  <b>{name}</b> · {evidence(name)}
                </p>
              ))}
              {[...details.required, ...details.preferred].map((name) => (
                <p key={name}>
                  <b>{name}</b> · {evidence(name)}
                </p>
              ))}
              <p>{details.reason} Readiness is illustrative and does not predict hiring.</p>
              <div className="actions">
                {bookmark(details)}
                {actions(details)}
              </div>
            </>
          )}
        </Panel>
      )}
    </main>
  );
}
