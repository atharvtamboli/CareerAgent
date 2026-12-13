export class MatchError extends Error {}

export type LiveJob = {
  title: string;
  company: string;
  source: string;
  location: string;
  url: string;
  skills: string[];
  early_career: boolean;
};

export type Matches = {fields:Record<string,string>;pages_without_text:number[]};
export async function matchFile(file: File, signal: AbortSignal): Promise<Matches> {
  const body = new FormData();
  body.append("file", file.type ? file : file.slice(0, file.size, "application/pdf"), "resume.pdf");
  const response = await fetch("/rest/resumes/review", {
    method: "POST",
    body,
    signal: AbortSignal.any([signal, AbortSignal.timeout(165000)]),
    credentials: "same-origin",
    cache: "no-store",
    redirect: "error",
    headers: { "X-Career-Request":"1","X-Resume-Consent":"1" },
  });
  const result = await response.json();
  if (!response.ok) throw new MatchError(response.status===401 ? "Sign in under Account before uploading." : result.message || result.detail || "Couldn’t match this PDF.");
  return result;
}
