"use client";

import { Bookmark, ChevronDown, LayoutGrid } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Crossing, UploadScene } from "@/components/Journey";
import { Dashboard } from "@/components/Dashboard";
import { Review } from "@/components/Review";
import { matchFile, MatchError, type Matches } from "@/lib/live-client";
import { Panel } from "@/components/Panel";
import { demoClient, type Stage } from "@/lib/career-client";
import type { CareerData, SkillState } from "@/lib/types";

export default function Home() {
  const [stage, setStage] = useState<Stage>("idle");
  const [file, setFile] = useState<File>();
  const [live, setLive] = useState(false);
  const [matches, setMatches] = useState<Matches>();
  const [message, setMessage] = useState("");

  const controller = useRef<AbortController | null>(null);
  const [data, setData] = useState<CareerData>();
  const [profile, setProfile] = useState(false);
  const [savedOnly, setSavedOnly] = useState(false);
  const [saved, setSaved] = useState<string[]>([]);
  const [done, setDone] = useState<string[]>([]);
  const [answers, setAnswers] = useState<Record<string, SkillState>>({});
  const [target, setTarget] = useState("api");
  const [budget, setBudget] = useState(2);
  const [skipped, setSkipped] = useState(false);
  const run = useRef(0);
  const results = useRef<Promise<CareerData | Matches> | null>(null);

  function show(next: Stage) {
    setStage(next);
    window.scrollTo(0, 0);
  }
  function reset() {
    run.current++;
    results.current = null;
    controller.current?.abort();
    setFile(undefined);
    setMatches(undefined);

    setLive(false);
    setSavedOnly(false);
    show("idle");
  }
  const fail = useCallback((error: unknown) => {
    setMessage(
      error instanceof MatchError
        ? error.message
        : "Check that the local API is running on port 8000 and try again.",
    );
    show("error");
  }, []);
  const finish = useCallback(
    async (id: number) => {
      if (!results.current) return;
      try {
        const loaded = await results.current;
        if (run.current !== id) return;
        if ("fields" in loaded) setMatches(loaded);
        else setData(loaded);
        setFile(undefined);
        results.current = null;
        show("ready");
      } catch (error) {
        if (run.current === id) fail(error);
      }
    },
    [fail],
  );
  function start(useFile = false) {
    const id = ++run.current;
    setLive(useFile);
    controller.current = new AbortController();
    setSkipped(false);
    results.current = useFile && file ? matchFile(file, controller.current.signal) : demoClient.load();
    results.current.catch((error) => {
      if (run.current === id) fail(error);
    });
    show("upload");
  }
  function openDashboard(onlySaved: boolean) {
    if(stage==="idle" || stage==="file_selected"){location.assign(onlySaved?"/studio/roles":"/matches");return;}
    setSavedOnly(onlySaved);
    if (live) return;
    run.current++;
    results.current = demoClient.load();
    void finish(run.current);
  }
  useEffect(() => {
    if (skipped) return;
    const id = run.current;
    const timer = (delay: number, next: () => void) => {
      const handle = setTimeout(() => {
        if (id === run.current) next();
      }, delay);
      return () => clearTimeout(handle);
    };
    if (stage === "upload") return timer(1300, () => setStage("analyzing"));
    if (stage === "analyzing")
      return timer(1550, async () => {
        try {
          await results.current;
          if (id === run.current) setStage("matching");
        } catch (error) {
          if (id === run.current) fail(error);
        }
      });
    if (stage === "matching") return timer(1900, () => void finish(id));
  }, [stage, skipped, finish, fail]);

  const ready = stage === "ready";
  const count = live ? 0 : saved.length;
  return (
    <>
      <header className="topbar">
        <div className="nav-shell">
          <button className="brand" onClick={reset} aria-label="JobBloom home">
            <i />
            JobBloom
          </button>
          <span className="mode">
            {live
              ? "Live jobs"
              : stage === "idle" || stage === "file_selected"
                ? "CareerAgent"
                : "Demo mode"}
          </span>
          <nav aria-label="Main navigation">
            {live ? (
              <button onClick={reset}>Cancel</button>
            ) : (
              <>
                <button
                  aria-current={ready && !savedOnly ? "page" : undefined}
                  onClick={() => openDashboard(false)}
                >
                  <LayoutGrid />
                  <span>Dashboard</span>
                </button>
                <button
                  aria-current={ready && savedOnly ? "page" : undefined}
                  onClick={() => openDashboard(true)}
                >
                  <Bookmark />
                  <span>Saved</span>
                  {count > 0 && <b>{count}</b>}
                </button>
                {ready ? (
                  <button
                    className="profile"
                    onClick={() => setProfile(true)}
                    aria-label="Profile"
                    aria-haspopup="dialog"
                  >
                    <i />
                    <span>Profile</span>
                    <ChevronDown size={16} />
                  </button>
                ) : <button onClick={()=>location.assign("/profile")}>Profile</button>}
              </>
            )}
          </nav>
        </div>
      </header>
      {ready && live && matches ? (
        <Review draft={matches} />
      ) : ready && data ? (
        <Dashboard
          {...{
            data,
            saved,
            setSaved,
            savedOnly,
            answers,
            setAnswers,
            target,
            setTarget,
            budget,
            setBudget,
            done,
            setDone,
            reset,
          }}
          showAll={() => openDashboard(false)}
        />
      ) : ["idle", "file_selected"].includes(stage) ? (
        <UploadScene
          filename={file?.name ?? ""}
          match={() => start(true)}
          start={() => start()}
          select={(selected) => {
            setFile(selected);
            setStage(selected ? "file_selected" : "idle");
          }}
        />
      ) : (
        <Crossing
          stage={stage}
          live={live}
          message={message}
          retry={() => start(live)}
          back={reset}
          skipped={skipped}
          skip={() => {
            setSkipped(true);
            void finish(++run.current);
          }}
        />
      )}
      {profile && (
        <Panel title="Explorer profile" close={() => setProfile(false)}>
          <p className="eyebrow">Synthetic student · Demo mode</p>
          <p>
            A computer science student exploring Python, APIs and platform engineering. Every sample
            result comes from this fictional profile.
          </p>
          <p>
            {saved.length} saved roles · {done.length} learning tasks complete
          </p>
          <p>Your demo changes last until you refresh. File contents are never read or sent.</p>
          <button
            className="action primary"
            onClick={() => {
              setProfile(false);
              reset();
            }}
          >
            Change resume
          </button>
        </Panel>
      )}
    </>
  );
}
