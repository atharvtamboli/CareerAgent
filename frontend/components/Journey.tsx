import Link from "next/link";
import { ArrowRight, FileCheck2, LockKeyhole, RotateCcw, Upload, X } from "lucide-react";
import { useRef, useState } from "react";
import { validateSelection, type Stage } from "@/lib/career-client";
import { World } from "./World";

export function Explorer() {
  return (
    <div
      className="explorer"
      role="img"
      aria-label="Pixel explorer wearing a backpack and a little green sprout"
    />
  );
}

type UploadProps = {
  filename: string;
  select: (file?: File) => void;
  match: () => void;
  start: () => void;
};

export function UploadScene({ filename, select, start, match }: UploadProps) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  function choose(files: FileList) {
    const problem = validateSelection(files);
    setError(problem || "");
    select(problem ? undefined : files[0]);
  }
  return (
    <main id="main" className="scene">
      <World />
      <div className="headline">
        <h1>
          <i className="spark" />
          Your career adventure
          <i className="spark" />
        </h1>
        <p>Every skill unlocks a new opportunity.</p>
      </div>
      <div className="hero">
        <section className="upload-box pixel-box" aria-label="Resume matching">
          <input
            ref={input}
            type="file"
            hidden
            accept=".pdf,application/pdf"
            aria-label="Select resume PDF"
            onChange={(e) => {
              if (e.target.files?.length) choose(e.target.files);
              e.target.value = "";
            }}
          />
          <div
            className={"dropzone" + (dragging ? " dragging" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragging(false);
            }}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              choose(e.dataTransfer.files);
            }}
          >
            {filename ? (
              <FileCheck2 className="filecheck" size={65} />
            ) : (
              <div className="paper" aria-hidden="true" />
            )}
            <h2>
              {filename ? "Resume selected" : dragging ? "Drop it here!" : "Drop your resume here"}
            </h2>
            {filename ? (
              <div className="filename">
                <span dir="auto">{filename}</span>
                <button onClick={() => select()} aria-label="Remove file">
                  <X size={19} />
                </button>
              </div>
            ) : error ? (
              <p role="alert">{error}</p>
            ) : (
              <p>PDF only · Up to 5 MiB</p>
            )}
            <button className="big-button" onClick={filename ? match : () => input.current?.click()}>
              {filename ? (
                <>
                  <ArrowRight /> Find real jobs
                </>
              ) : (
                <>
                  <Upload /> Upload resume
                </>
              )}
            </button>
          </div>
          <div className="flex items-center justify-center">
            {!filename && <Link className="demo-link" href="/alerts">Job alerts</Link>}
            <button className="demo-link" onClick={filename ? () => input.current?.click() : start}>
              {filename ? (
                <>
                  <RotateCcw size={17} /> Replace file
                </>
              ) : (
                <>
                  Explore demo instead <ArrowRight size={18} />
                </>
              )}
            </button>
            {filename && (
              <button className="demo-link" onClick={start}>
                Start simulation
              </button>
            )}
          </div>
          <p className="privacy">
            <LockKeyhole size={15} />{" "}
            {filename
              ? "By continuing, you consent to server extraction and saving draft evidence for review. No file goes to employers."
              : "Sign in before uploading. Review your details before matching."}
          </p>
        </section>
        <div className="character">
          <div className="bubble">
            {filename ? "All packed!" : "Let’s go!"} <i className="heart" />
          </div>
          <Explorer />
        </div>
      </div>
    </main>
  );
}

const stages = ["upload", "analyzing", "matching"];
const captions = ["Packing your backpack…", "Exploring sample skills…", "Opportunities ready!"];

export function Crossing({
  stage,
  skip,
  retry,
  back,
  skipped,
  live,
  message,
}: {
  live: boolean;
  message: string;
  stage: Stage;
  skip: () => void;
  retry: () => void;
  back: () => void;
  skipped: boolean;
}) {
  const index = stages.indexOf(stage);
  const error = stage === "error";
  return (
    <main id="main" className={"scene crossing " + stage}>
      <World crossing />
      <div className="stage-panel pixel-box">
        <p className="eyebrow">
          {live ? "Private PDF · Public job boards" : "Synthetic demo · Simulation"}
        </p>
        <h1 aria-live="polite">
          {error
            ? live
              ? "Search paused"
              : "Couldn’t load the sample"
            : live
              ? ["Reading your PDF…", "Checking job boards…", "Search complete!"][index]
              : captions[index]}
        </h1>
        {error && live && (
          <p className="mb-4" role="alert">
            {message}
          </p>
        )}
        {error ? (
          <div className="flex justify-center gap-3">
            <button className="action" onClick={retry}>
              Retry
            </button>
            <button className="action" onClick={back}>
              Replace file
            </button>
          </div>
        ) : (
          <>
            <ol>
              {["Upload", "Analyze", "Discover"].map((label, i) => (
                <li key={label} aria-current={index === i ? "step" : undefined}>
                  <span />
                  {label}
                </li>
              ))}
            </ol>
            <button className="demo-link" onClick={skip} disabled={skipped}>
              {skipped ? "Waiting for results…" : "Skip animation"} <ArrowRight size={18} />
            </button>
          </>
        )}
      </div>
      <div className="traffic" aria-hidden="true">
        <i />
        <i />
        <i />
      </div>
      <div className="walker">
        <Explorer />
        {stage === "upload" && <div className="flying-paper paper" />}
      </div>
    </main>
  );
}
