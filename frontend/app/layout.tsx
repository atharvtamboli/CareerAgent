import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "Opportunities | CareerAgent", description: "Find student opportunities on employer career boards." };
export default function Layout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body><a href="#main" className="skip">Skip to content</a><nav className="workspace-links" aria-label="Student workspace"><a href="/home">Home</a><a href="/matches">Opportunities</a><a href="/tracker">Applications</a><a href="/practice">Career coach</a><a href="/integrations">Inbox</a><a href="/agenda">Calendar</a></nav>{children}</body></html>;
}
