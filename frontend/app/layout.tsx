import type { Metadata } from "next";
import localFont from "next/font/local";
import Link from "next/link";
import "./globals.css";
const sans = localFont({
  src: "../../static/fonts/dm-sans.woff2",
  weight: "400 800",
  variable: "--sans",
});
const serif = localFont({
  src: "../../static/fonts/instrument-serif.woff2",
  variable: "--serif",
});
// Every page renders per request so proxy.ts can issue a fresh script nonce.
export const dynamic = "force-dynamic";
export const metadata: Metadata = {

  title: "Opportunities | CareerAgent",
  description: "Find student opportunities on employer career boards.",
};
export default function Layout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={sans.variable + " " + serif.variable}>
      <body>
        <a href="#main" className="skip">
          Skip to content
        </a>
        <header className="bar">
          <nav aria-label="Student workspace">
            <Link className="wordmark" href="/">
              <svg
                width="30"
                height="30"
                viewBox="0 0 48 48"
                aria-hidden="true"
              >
                <rect width="48" height="48" rx="14" fill="#e76638" />
                <path
                  d="M10 34 23.5 10 38 34h-8l-6.5-12-6.5 12Z"
                  fill="white"
                />
                <circle cx="36" cy="11" r="4" fill="#ffd599" />
              </svg>
              CareerAgent
            </Link>
            <div className="links">
              <Link href="/">Explore</Link>
              <Link href="/matches">Matches</Link>
              <Link href="/tracker">Applications</Link>
              <Link href="/practice">Practice</Link>
              <Link href="/agenda">Calendar</Link>
            </div>
            <a className="account" href="/profile">
              My profile <span aria-hidden="true">↗</span>
            </a>
          </nav>
        </header>
        {children}
        <footer>
          <a href="/studio/account">New workspace</a>
          <a href="/home">Workspace</a>
          <a href="/integrations">Inbox</a>
          <a href="/sources">Sources</a>
          <a href="/privacy">Privacy</a>
        </footer>
      </body>
    </html>
  );
}
