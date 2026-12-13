import path from "node:path";
const pilot = process.env.CAREER_PILOT_ORIGIN || "http://127.0.0.1:5050";
// Keep in step with the matcher in proxy.ts, which skips these proxied routes.
const pilotPaths = [

  "account",
  "home",
  "profile",
  "openings",
  "job",
  "alerts",
  "applications",
  "coach",
  "discover",
  "calendar",
  "calendar.ics",
  "privacy",
  "integrations",
  "gmail",
  "auth",
  "opportunities",
  "sources",
  "logout",
  "static",
  "api/v1/me",
];

export default {
  turbopack: { root: path.resolve(process.cwd(), "..") },
  async rewrites() {
    const api = process.env.CAREER_API_ORIGIN || "http://127.0.0.1:8000";
    return [
      { source: "/rest/:path*", destination: api + "/api/v1/:path*" },
      ...pilotPaths.map((path) => ({
        source: "/" + path + "/:rest*",
        destination: pilot + "/" + path + "/:rest*",
      })),
    ];
  },
};
