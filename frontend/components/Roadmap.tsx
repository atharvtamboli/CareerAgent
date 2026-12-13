import { Flag, Hammer } from "lucide-react";
import type { CareerData } from "@/lib/types";

type Props = {
  data: CareerData;
  target: string;
  setTarget: (id: string) => void;
  budget: number;
  setBudget: (hours: number) => void;
  done: string[];
  setDone: (ids: string[]) => void;
};

export function Roadmap({ data, target, setTarget, budget, setBudget, done, setDone }: Props) {
  const plan = data.plans.find((p) => p.jobId === target);
  if (!plan)
    return (
      <section id="roadmap" className="sheet">
        No plan for this role yet.
      </section>
    );
  const { tasks, project } = plan;
  const title = (id: string) => data.jobs.find((j) => j.id === id)?.title;
  const taskId = (i: number) => target + "-" + tasks[i].skill + "-" + i;
  const finished = tasks.filter((_, i) => done.includes(taskId(i))).length;
  const remaining = tasks.reduce((sum, t, i) => sum + (done.includes(taskId(i)) ? 0 : t.hours), 0);
  return (
    <section id="roadmap" tabIndex={-1} className="sheet">
      <h2>
        <Flag /> Level-up roadmap
      </h2>
      <div className="plan-controls">
        <label>
          Target role
          <select value={target} onChange={(e) => setTarget(e.target.value)}>
            {data.plans.map((p) => (
              <option key={p.jobId} value={p.jobId}>
                {title(p.jobId)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Daily time
          <select value={budget} onChange={(e) => setBudget(Number(e.target.value))}>
            {[1, 2, 3].map((h) => (
              <option value={h} key={h}>
                {h} {h === 1 ? "hour" : "hours"}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p>
        <b>Start with</b> · {plan.prerequisites}
      </p>
      <p aria-live="polite">
        {finished} of {tasks.length} tasks complete · {remaining} hours left · About{" "}
        {Math.ceil(remaining / budget)} study days
      </p>
      <progress max={tasks.length} value={finished} aria-label="Learning progress" />
      <div className="tasks">
        {tasks.map((task, i) => {
          const id = taskId(i);
          return (
            <label key={id}>
              <input
                type="checkbox"
                checked={done.includes(id)}
                onChange={(e) =>
                  setDone(e.target.checked ? [...done, id] : done.filter((v) => v !== id))
                }
              />
              <span>
                <b>{task.title}</b>
                <small>
                  {task.skill} · {task.hours}h · {task.resource.startsWith("https://")?<a href={task.resource} target="_blank" rel="noreferrer">Learning resource</a>:"Sample resource - "+task.resource}
                </small>
              </span>
            </label>
          );
        })}
      </div>
      <p>Estimates cover practice tasks only. Review your skills in the inventory after practicing.</p>
      <div className="project">
        <div className="eyebrow flex gap-2 items-center">
          <Hammer size={18} />
          Portfolio project
        </div>
        <h3>{project.title}</h3>
        <p>
          {project.difficulty} · {project.hours} hours · {project.skills.join(" + ")}
        </p>
        <p>{project.description}</p>
        <details>
          <summary>Project milestones & deliverable</summary>
          <ol>
            {project.milestones.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <p>
            <b>Deliverable</b> · {project.deliverable}
          </p>
        </details>
        <p>Practice for {project.jobIds.map(title).join(" and ")}.</p>
      </div>
    </section>
  );
}
