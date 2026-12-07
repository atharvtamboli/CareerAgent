import { cookies } from "next/headers";

type PrivateResult<T> =
  | { state: "ready"; data: T }
  | { state: "signedOut" | "failed" };

export async function privateList<T>(
  resource: "applications" | "calendar" | "learning-plans", before?: string
): Promise<PrivateResult<T>> {
  const session = (await cookies()).get("session");
  if (!session) return {state: "signedOut"};
  const url = new URL("/api/v1/me/" + resource, process.env.CAREER_PILOT_ORIGIN || "http://127.0.0.1:5050");
  if (before !== undefined) url.searchParams.set("before", before);
  try {
    const response = await fetch(url, {
      headers: { Cookie: "session=" + encodeURIComponent(session.value) },
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(8000)
    });
    if (response.status === 401) return {state: "signedOut"};
    if (!response.ok) return {state: "failed"};
    return {state: "ready", data: await response.json() as T};
  } catch {
    return {state: "failed"};
  }
}
