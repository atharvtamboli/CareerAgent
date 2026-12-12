import type {components} from "./api";

type Model = components["schemas"];
type Requests = {
  "auth/login": Model["Credentials"];
  "auth/register": Model["Credentials"];
  "me/applications": Model["Role"];
  "me/imports": Model["Notice"];
  "me/practice": Model["Practice"];
  "me/privacy/delete": Model["Password"];
  "me/privacy/export": Model["Password"];
};

export async function submit<K extends keyof Requests>(path: K, body: Requests[K]): Promise<unknown> {
  const result = await fetch("/api/v1/" + path, {
    credentials: "same-origin", method: "POST", cache: "no-store",
    headers: {"Content-Type":"application/json", "X-Career-Request":"1"},
    body: JSON.stringify(body)
  });
  if (!result.ok) throw new Error("Request failed (" + result.status + ")");
  return result.json();
}
