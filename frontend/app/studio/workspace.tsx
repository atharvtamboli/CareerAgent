"use client";
import { useState, useEffect, FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { labels } from "@/lib/sections";
import type { components } from "../../lib/api";
const inputLabels: Record<string, string> = {
  resume: "R�sum�",
  cover: "Cover letter",
  answers: "Screening answers",
  url: "Listing URL",
  title: "Title",
  company: "Employer",
  description: "Description",
};
type Fields = Record<string, string>;
type Job = {
  id: string;
  company: string;
  title: string;
  location: string;
  url: string;
  description: string;
  employer_url?: string;
  name_verified?: boolean | null;
  board_slug?: string;
  verification?: string;
  posted_at?: string;
  source_links?: string[];
};
type Entry = Partial<Job> & {
  amount?: number;
  job?: Job;
  job_id?: string;
  state?: string;
  date?: string;
  due?: string;
  created?: string;
  status?: string;
  objective?: string;
  completed?: number;
  healthy?: boolean;
  fields?: string;
  requirements?: { message: string }[];
};
type Version = {
  id: number;
  created: string;
  reviewed: number;
  resume: string;
  cover: string;
  answers: string;
};
type Data = {
  items?: Entry[];
  fields?: Fields;
  confirmed?: boolean;
  evidence?: string;
  next_cursor?: string;
  unavailable_sources?: number;
  matches?: boolean;
  deadlines?: boolean;
  job?: Job;
  requirements?: { message: string }[];
  versions?: Version[];
  application?: Entry;
};
const nav = [
  "openings",
  "matches",
  "applications",
  "calendar",
  "learning-plans",
  "profile",
];
const more = [
  "roles",
  "alerts",
  "imports",
  "revisions",
  "privacy",
  "billing",
  "sources",
];
const base = "/rest/";
const link = (page: string) => "/studio/" + page;
const encode = encodeURIComponent;
async function api<T = Data>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  if(path==="resumes/review" && body instanceof FormData){
    if(!body.has("consent")) throw new Error("Consent required");
    body.delete("consent");
  }
  const file = body instanceof FormData;
  const r = await fetch(base + path, {
    method,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "X-Career-Request": "1",...(path==="resumes/review"?{"X-Resume-Consent":"1"}:{}),
      ...(!file && body ? { "Content-Type": "application/json" } : {}),
    },
    body: file ? body : body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    if (r.status === 401 && !path.startsWith("auth/"))
      location.assign(link("account"));
    const error = await r.json().catch(() => ({}));
    throw Error(
      typeof error.detail === "string"
        ? error.detail
        : "Could not complete this request. Check the fields and try again.",
    );
  }
  return r.json();
}
function values(form: HTMLFormElement) {
  return Object.fromEntries(new FormData(form)) as Fields;
}
function download(data: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = "careeragent.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
function Input({
  name,
  label,
  initial = "",
  type = "text",
  required = false,
}: {
  name: string;
  label: string;
  initial?: string;
  type?: string;
  required?: boolean;
}) {
  return (
    <label>
      {label}
      {type === "area" ? (
        <textarea
          name={name}
          rows={4}
          required={required}
          defaultValue={initial}
        />
      ) : (
        <input
          name={name}
          type={type}
          required={required}
          defaultValue={initial}
        />
      )}
    </label>
  );
}
function Consent({ children }: { children: React.ReactNode }) {
  return (
    <label className="check">
      <input required type="checkbox" name="consent" value="true" />
      {children}
    </label>
  );
}
function External({ url }: { url?: string }) {
  return url?.startsWith("https://") ? (
    <a className="external" href={url} rel="noreferrer" target="_blank">
      Employer listing ↗
    </a>
  ) : null;
}
const profileLabels: Fields = {
  name: "Full name",
  roles: "Target roles",
  locations: "Locations",
  skills: "Skills",
  degree: "Degree",
  branch: "Discipline",
  college: "College",
  college_tier: "College tier",
  study_year: "Study year",
  year: "Graduation year",
  graduation_month: "Graduation month",
  experience_years: "Years of experience",
  cgpa: "CGPA",
  backlogs: "Active backlogs",
  education: "Education",
  projects: "Projects",
  experience: "Experience",
  email: "Contact email",
  phone: "Phone",
  links: "Portfolio links",
  work_authorization: "Work authorization",
};
export default function Workspace({ section }: { section: string[] }) {
  const [sectionName = "profile", first] = section;
  const page = Object.prototype.hasOwnProperty.call(labels, sectionName)
    ? sectionName
    : "missing";
  const kitPath = "me/applications/" + encode(first || "");
  const endpoint: Fields = {
    profile: "me/profile",
    matches: "me/matches",
    openings: "openings",
    job: "me/job",
    kit: kitPath,
    sources: "sources",
    applications: "me/applications",
    calendar: "me/calendar",
    roles: "me/roles",
    imports: "me/imports",
    revisions: "me/revisions",
    alerts: "me/alerts",
    "learning-plans": "me/learning-plans",
    billing: "billing/orders",
    preferences: "me/preferences",
  };
  const path = Object.prototype.hasOwnProperty.call(endpoint, page)
    ? endpoint[page]
    : undefined;
  const [data, setData] = useState<Data>({});
  const [error, setError] = useState(""),
    [note, setNote] = useState(""),
    [loading, setLoading] = useState(Boolean(path)),
    [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<components["schemas"]["Review"]>();
  const [messages, setMessages] = useState<string[]>([]);
  const [preview, setPreview] = useState<Fields>();
  const router = useRouter();
  const params = useSearchParams();
  const search = params.toString();
  const [generation, setGeneration] = useState(0);
  const refresh = () => setGeneration((g) => g + 1);

  const role = { company: data.job?.company, job_id: data.job?.id };
  useEffect(() => {
    let active = true;
    if (!path) return;
    api<Data | Entry[]>(path + (search ? "?" + search : ""))
      .then((result) => {
        if (active) setData(Array.isArray(result) ? { items: result } : result);
      })
      .catch((e) => {
        if (active) setError(e.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [path, search, generation]);
  async function run(action: () => Promise<void>) {
    if (busy) return;
    setError("");
    setNote("");
    setBusy(true);
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }
  function submit(
    fn: (
      fields: Fields,
      form: HTMLFormElement,
      action: string,
    ) => Promise<void>,
  ) {
    return (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const form = event.currentTarget;
      const action =
        ((event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement)
          ?.value || "";
      void run(() => fn(values(form), form, action));
    };
  }
  const go = (page: string) => router.push(link(page));
  function connect(kind: string) {
    return run(async () => {
      const r = await api<{ url: string }>(
        "connections/" + kind + "/start",
        "POST",
        { consent: true },
      );
      location.assign(r.url);
    });
  }
  const fields = { ...data.fields, ...draft?.fields };
  const version = data.versions?.[0];
  const rows = data.items;
  return (
    <main id="main" className="studio">
      <nav aria-label="Workspace">
        <Link className="wordmark" href="/">
          JobBloom
        </Link>
        {page !== "account" &&
          nav.map((n) => (
            <Link
              key={n}
              aria-current={page === n ? "page" : undefined}
              href={link(n)}
            >
              {labels[n]}
            </Link>
          ))}
        {page !== "account" && (
          <details>
            <summary>More</summary>
            <div>
              {more.map((n) => (
                <Link href={link(n)} key={n}>
                  {labels[n]}
                </Link>
              ))}
              <button
                onClick={() =>
                  run(async () => {
                    await api("logout", "POST");
                    go("account");
                  })
                }
              >
                Sign out
              </button>
            </div>
          </details>
        )}
      </nav>
      <h1>{labels[page] || "Page unavailable"}</h1>
      {error && (
        <p role="alert">
          {error} <Link href={link("account")}>Account</Link>
        </p>
      )}
      {(busy || loading || note) && (
        <p role="status">{busy ? "Working…" : loading ? "Loading…" : note}</p>
      )}
      {!loading && (
        <fieldset disabled={busy}>
          {page === "account" && (
            <>
              <form
                onSubmit={submit(async (f, _, action) => {
                  await api("auth/" + action, "POST", f);
                  go("profile");
                })}
              >
                <Input label="Email" name="email" type="email" required />
                <Input
                  label="Password"
                  name="password"
                  type="password"
                  required
                />
                <p>
                  Use at least 12 characters. An essential cookie keeps you
                  signed in.
                </p>
                <div>
                  <button value="login">Sign in</button>
                  <button value="register">Create account</button>
                </div>
              </form>
              <button onClick={() => connect("google")}>
                Sign in with linked Google account
              </button>
            </>
          )}
          {page === "profile" && data.fields && (
            <>
              <form
                onSubmit={submit(async (_, form) => {
                  const result = await api<components["schemas"]["Review"]>(
                    (new FormData(form).get("file") as File)?.name?.toLowerCase().endsWith(".pdf") ? "resumes/review" : "me/resume",
                    "POST",
                    new FormData(form),
                  );
                  setDraft(result);
                  setNote(
                    "Review suggestions below. Your saved profile has not changed.",
                  );
                })}
              >
                <label>
                  Résumé · PDF, DOCX or TXT up to 2 MB
                  <input
                    type="file"
                    name="file"
                    accept=".pdf,.docx,.txt"
                    required
                  />
                </label>
                <Consent>Extract this document for my review.</Consent>
                <button>Read résumé</button>
              </form>
              <form
                key={JSON.stringify(draft)}
                onSubmit={submit(async (f) => {
                  delete f.consent;
                  await api("me/profile", "PUT", { fields: f, confirm: true });
                  router.push("/matches");
                })}
              >
                <h2>Review your details</h2>
                <div className="fields">
                  {Object.keys({ ...profileLabels, ...fields }).map((k) => (
                    <Input
                      key={k}
                      name={k}
                      label={
                        (profileLabels[k] || k) +
                        (draft?.confidence?.[k] ? " · suggested" : "")
                      }
                      required={k === "name"}
                      initial={fields[k]}
                      type={
                        [
                          "education",
                          "experience",
                          "projects",
                          "other",
                          "summary",
                        ].includes(k)
                          ? "area"
                          : "text"
                      }
                    />
                  ))}
                </div>
                <Consent>I confirm these details are accurate.</Consent>
                <button>Confirm profile</button>
              </form>
              <button onClick={() => connect("google")}>
                Link Google sign-in
              </button>
            </>
          )}
          {page === "openings" && !!data.unavailable_sources && <p role="status">{data.unavailable_sources} boards could not refresh. Showing cached openings.</p>}
          {page === "openings" && (
            <form>
              <Input
                name="q"
                label="Role, company or location"
                initial={params.get("q") || ""}
              />
              <details>
                <summary>More filters</summary>
                <Input name="location" label="Location" initial={params.get("location") || ""} />
                <label>Posted within<select name="days" defaultValue={params.get("days") || "0"}>
                  <option value="0">Any time</option><option value="1">24 hours</option><option value="7">7 days</option><option value="30">30 days</option>
                </select></label>
                <Input name="employment" label="Employment type" initial={params.get("employment") || ""} />
                <Input
                  name="employer"
                  label="Exact employer"
                  initial={params.get("employer") || ""}
                />
                <label>
                  Workplace
                  <select
                    name="workplace"
                    defaultValue={params.get("workplace") || ""}
                  >
                    <option value="">All workplaces</option>
                    <option value="remote">Remote</option>
                    <option value="hybrid">Hybrid</option>
                    <option value="on-site">On-site</option>
                  </select>
                </label>
                <label>
                  Role type
                  <select
                    name="role"
                    defaultValue={params.get("role") || ""}
                  >
                    <option value="">All roles</option>
                    <option value="internship">Internships</option>
                  </select>
                </label>
              </details>
              <button>Search</button>
            </form>
          )}
          {page === "matches" && (
            <>
              <nav aria-label="Eligibility">
                {["recommended", "review", "excluded"].map((v, i) => (
                  <Link key={v} href={"?bucket=" + v}>
                    {["Recommended", "Needs review", "Excluded"][i]}
                  </Link>
                ))}
              </nav>
              {data.confirmed === false && (
                <Link href={link("profile")}>Confirm your profile</Link>
              )}
            </>
          )}
          {page === "calendar" && (
            <a href={base + "me/calendar.ics"} download>
              Download calendar
            </a>
          )}
          {page === "preferences" && typeof data.matches === "boolean" && (
            <form
              onSubmit={submit(async (f) => {
                await api("me/preferences", "PUT", {
                  matches: !!f.matches,
                  deadlines: !!f.deadlines,
                });
                go("alerts");
              })}
            >
              <label className="check">
                <input
                  type="checkbox"
                  name="matches"
                  defaultChecked={data.matches}
                />
                New matches
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  name="deadlines"
                  defaultChecked={data.deadlines}
                />
                Saved role deadlines
              </label>
              <button>Save preferences</button>
            </form>
          )}
          {page === "alerts" && (
            <p>
              <Link href={link("preferences")}>Alert preferences</Link>
            </p>
          )}
          {page === "alerts" && (
            <button
              onClick={() =>
                run(async () => {
                  await api("me/alerts/read", "POST");
                  setNote("Marked as read.");
                })
              }
            >
              Mark all read
            </button>
          )}
          {rows &&
            (!rows.length ? (
              page === "openings" && search ? (
                <p>
                  No roles match that search.{" "}
                  <Link href={link("openings")}>Clear search</Link>
                </p>
              ) : (
                <p>
                  No entries yet. <Link href={link("openings")}>Explore roles</Link>
                </p>
              )
            ) : (
              <ul>
                {rows.map((item, i) => {
                  const j: Entry = item.job || item;
                  const detail = link(
                    "job?" +
                      new URLSearchParams({
                        company: j.company || "",
                        jid: j.job_id || j.id || "",
                      }),
                  );
                  return (
                    <li key={i}>
                      <small>
                        {[
                          j.name_verified === false ? (j.board_slug || "Unknown") + " (name unverified)" : j.company,
                          j.location,
                          j.due,
                          j.created &&
                            new Date(j.created).toLocaleDateString("en-IN"),
                          j.status,
                          j.state,
                          j.amount ? "INR " + j.amount / 100 : "",
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </small>
                      <h2>
                        {page === "applications" ? (
                          <Link href={link("kit/" + j.id)}>{j.title}</Link>
                        ) : ["openings", "roles", "matches", "alerts"].includes(
                            page,
                          ) ? (
                          <Link href={page==="openings"?"/opening?"+new URLSearchParams({company:j.company||"",job_id:j.id||""}):detail}>{j.title || j.company}</Link>
                        ) : (
                          j.title || j.objective
                        )}
                      </h2>
                      {item.requirements?.map((r, n) => (
                        <p key={n}>{r.message}</p>
                      ))}
                      {j.fields && (
                        <pre>
                          {JSON.stringify(JSON.parse(j.fields), null, 2)}
                        </pre>
                      )}
                      {j.objective && (
                        <>
                          <p>{j.objective}</p>
                          <button
                            onClick={() =>
                              run(async () => {
                                await api(
                                  "me/tasks/" +
                                    j.id +
                                    "?completed=" +
                                    !j.completed,
                                  "PUT",
                                );
                                refresh();
                              })
                            }
                          >
                            {j.completed ? "Reopen" : "Complete"}
                          </button>
                        </>
                      )}
                      {page === "sources" && (
                        <>
                          <p>{j.healthy ? "Healthy" : "Check source"}</p>
                          <button
                            onClick={() =>
                              run(async () => {
                                await api("sources/refresh", "POST", {
                                  company: j.company,
                                });
                                setNote("Scheduled within source limits.");
                              })
                            }
                          >
                            Schedule refresh
                          </button>
                        </>
                      )}
                      {page === "billing" &&
                        ["pending", "paid"].includes(j.state || "") && (
                          <button
                            onClick={() =>
                              run(async () => {
                                await api(
                                  "billing/orders/" +
                                    j.id +
                                    "/" +
                                    (j.state === "paid" ? "refund" : "cancel"),
                                  "POST",
                                );
                                refresh();
                              })
                            }
                          >
                            {j.state === "paid"
                              ? "Refund test pass"
                              : "Cancel checkout"}
                          </button>
                        )}
                      {page === "openings" && <>
                        <p><strong className="pill">{j.verification === "verified" ? "Verified" : "Verification unknown"}</strong> Posted {j.posted_at && Number.isFinite(Date.parse(j.posted_at)) ? new Date(j.posted_at).toLocaleDateString("en-IN") : "unknown"}</p>
                        {j.source_links?.filter(u=>u!==j.employer_url).map((u,i)=><a key={u} href={u} target="_blank" rel="noreferrer">Source {i+1}</a>)}
                      </>}
                      <External url={j.employer_url || j.url} />
                    </li>
                  );
                })}
              </ul>
            ))}
          {data.next_cursor && (
            <Link
              href={
                "?" +
                new URLSearchParams({
                  q: params.get("q") || "",
                  ...Object.fromEntries(params),
                  cursor: data.next_cursor,
                })
              }
            >
              Next roles
            </Link>
          )}
          {page === "job" && data.job && (
            <>
              <h2>{data.job.title}</h2>
              <p>
                {data.job.company} · {data.job.location}
              </p>
              <External url={data.job.url} />
              {data.requirements?.map((r, i) => (
                <p key={i}>{r.message}</p>
              ))}
              <details>
                <summary>Full description</summary>
                <pre>{data.job.description}</pre>
              </details>
              <form
                onSubmit={submit(async (f, _, state) => {
                  await api("me/roles", "PUT", {
                    ...role,
                    state,
                    reminder: f.reminder || null,
                  });
                  setNote("Preference updated.");
                })}
              >
                <Input
                  name="reminder"
                  label="Reminder (optional)"
                  type="date"
                />
                <div>
                  <button value="saved">Save</button>
                  <button value="dismissed">Dismiss</button>
                  <button value="clear">Clear</button>
                </div>
              </form>
              <button
                onClick={() =>
                  run(async () => {
                    const r = await api<{ id: number }>(
                      "me/applications",
                      "POST",
                      role,
                    );
                    go("kit/" + r.id);
                  })
                }
              >
                Prepare application
              </button>
              <form
                onSubmit={submit(async (f) => {
                  const r = await api<{ advice: string | { answer: string } }>(
                    "me/practice",
                    "POST",
                    {
                      ...role,
                      due: f.due,
                      question: f.question,
                      local_consent: !!f.local,
                    },
                  );
                  setNote(
                    typeof r.advice === "string" ? r.advice : r.advice.answer,
                  );
                })}
              >
                <h2>Practice for this role</h2>
                <Input type="date" name="due" label="Practice by" required />
                <Input label="Question (optional)" name="question" />
                <label className="check">
                  <input type="checkbox" name="local" />
                  Use local AI for this question
                </label>
                <button>Build practice plan</button>
              </form>
            </>
          )}
          {version && (
            <>
              <h2>{data.application?.title}</h2>
              <form
                onSubmit={submit(async (f) => {
                  await api(kitPath, "PUT", {
                    ...f,
                    due: f.due || null,
                    reviewed: !!f.reviewed,
                  });
                  refresh();
                })}
              >
                {(["resume", "cover", "answers"] as const).map((k) => (
                  <Input
                    key={k}
                    type="area"
                    label={inputLabels[k] || k}
                    name={k}
                    initial={version[k]}
                  />
                ))}
                <label>
                  Status
                  <select name="status" defaultValue={data.application?.status}>
                    {[
                      "Preparing",
                      "Applied",
                      "Assessment",
                      "Interview",
                      "Offer",
                      "Rejected",
                      "Withdrawn",
                    ].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                </label>
                <Input
                  name="due"
                  type="date"
                  label="Follow-up"
                  initial={data.application?.due}
                />
                <label className="check">
                  <input type="checkbox" name="reviewed" />I reviewed this
                  version for accuracy.
                </label>
                <button>Save version</button>
              </form>
              {data.versions?.map((v) => (
                <p key={v.id}>
                  <time dateTime={v.created}>
                    {new Date(v.created).toLocaleString("en-IN", {
                      dateStyle: "medium",
                      timeStyle: "short",
                    })}
                  </time>{" "}
                  {v.reviewed ? (
                    <a download href={base + kitPath + "/" + v.id + "/docx"}>
                      Download DOCX
                    </a>
                  ) : null}{" "}
                  <button
                    onClick={() =>
                      run(async () => {
                        await api(kitPath + "/" + v.id + "/restore", "POST");
                        refresh();
                      })
                    }
                  >
                    Restore draft
                  </button>
                </p>
              ))}
            </>
          )}
          {page === "imports" && (
            <>
              <details>
                <summary>Selected Gmail messages</summary>
                <button onClick={() => connect("gmail")}>
                  Allow temporary Gmail access
                </button>
                <form
                  onSubmit={submit(async (f) => {
                    setMessages(
                      await api<string[]>("connections/gmail/search", "POST", {
                        query: f.query,
                        consent: true,
                      }),
                    );
                  })}
                >
                  <Input label="Search Gmail" name="query" required />
                  <Consent>Search my mailbox for this query.</Consent>
                  <button>Search messages</button>
                </form>
                {messages.length > 0 && (
                  <form
                    onSubmit={submit(async (f) =>
                      setPreview(
                        await api<Fields>("connections/gmail/preview", "POST", {
                          ...f,
                          consent: true,
                        }),
                      ),
                    )}
                  >
                    <label>
                      Message
                      <select name="message_id">
                        {messages.map((id) => (
                          <option key={id}>{id}</option>
                        ))}
                      </select>
                    </label>
                    <Input label="Employer" name="company" required />
                    <Input label="Listing URL" name="url" type="url" required />
                    <Consent>Read only this selected message.</Consent>
                    <button>Preview</button>
                  </form>
                )}
                <button
                  onClick={() =>
                    run(async () => {
                      await api("connections/gmail", "DELETE");
                      refresh();
                    })
                  }
                >
                  Disconnect Gmail
                </button>
              </details>
              <form
                key={JSON.stringify(preview)}
                onSubmit={submit(async (f, form) => {
                  const file = new FormData(form).get("file") as File;
                  const kind = file.size
                    ? file.name.toLowerCase().endsWith(".csv")
                      ? "campus"
                      : "email"
                    : "paste";
                  await api("me/imports", "POST", {
                    consent: true,
                    kind,
                    raw: file.size ? await file.text() : "",
                    fields: {
                      title: f.title,
                      company: f.company,
                      url: f.url,
                      description: f.description,
                    },
                  });
                  refresh();
                })}
              >
                <label>
                  CSV or EML (optional)
                  <input type="file" name="file" accept=".csv,.eml" />
                </label>
                {["company", "title", "url", "description"].map((k) => (
                  <Input
                    key={k}
                    name={k}
                    label={inputLabels[k] || k}
                    type={k === "description" ? "area" : "text"}
                    initial={preview?.[k]}
                  />
                ))}
                <Consent>I have permission to import this notice.</Consent>
                <button>Import privately</button>
              </form>
              <button
                onClick={() =>
                  run(async () => {
                    if (
                      confirm("Delete all private notices and linked drafts?")
                    ) {
                      await api("me/imports", "DELETE");
                      refresh();
                    }
                  })
                }
              >
                Revoke imports
              </button>
            </>
          )}
          {page === "privacy" && (
            <form
              onSubmit={submit(async (f, _, action) => {
                const result = await api("me/privacy/" + action, "POST", f);
                if (action === "delete") go("account");
                else download(result);
              })}
            >
              <Input
                name="password"
                label="Confirm password"
                type="password"
                required
              />
              <button value="export">Export my data</button>
              <Input
                name="confirmation"
                label="To delete your account, type DELETE"
              />
              <button value="delete">Delete account permanently</button>
            </form>
          )}
          {page === "billing" && (
            <>
              <p>
                All existing tools are free. The optional test pass unlocks a
                practice JSON export. No real charge.
              </p>
              <button
                onClick={() =>
                  run(async () => {
                    const r = await api<{ url: string }>(
                      "billing/checkout",
                      "POST",
                    );
                    location.assign(r.url);
                  })
                }
              >
                Test checkout
              </button>
              <button
                onClick={() =>
                  run(async () =>
                    download(await api("billing/practice-export")),
                  )
                }
              >
                Download practice
              </button>
            </>
          )}
        </fieldset>
      )}
    </main>
  );
}
