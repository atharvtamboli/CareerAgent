// Workspace section names and their visible titles. Shared by the client
// Workspace component and the server pages that set the document title.
export const labels: Record<string, string> = {
  profile: "My profile",
  matches: "My matches",
  openings: "Open roles",
  job: "Role details",
  roles: "Saved and dismissed",
  applications: "Applications",
  kit: "Application kit",
  calendar: "Calendar",
  "learning-plans": "Practice",
  imports: "Private inbox",
  privacy: "Privacy",
  sources: "Sources",
  alerts: "Alerts",
  preferences: "Alert preferences",
  revisions: "Profile history",
  account: "Your workspace",
  billing: "Practice export",
};

export function sectionTitle(name: string | undefined) {
  const key = name ?? "profile";
  return Object.prototype.hasOwnProperty.call(labels, key) ? labels[key] : "Page unavailable";
}
