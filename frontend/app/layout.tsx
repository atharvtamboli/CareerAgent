import "@fontsource/jersey-10/latin-400.css";
import "@fontsource-variable/dm-sans";
import "./globals.css";
import "./dashboard.css";

export const dynamic = "force-dynamic";
export const metadata = {
  title: "JobBloom • Pixel Career Journey",
  description:
    "Explore a sample career path, find opportunities and build a portfolio in JobBloom’s pixel world.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body><nav className="career-nav" aria-label="Career workspace">
{Object.entries({"/":"Journey","/account":"Account","/profile":"Profile","/matches":"Matches","/alerts":"Job alerts","/openings":"Openings","/tracker":"Applications","/agenda":"Agenda","/practice":"Coach","/studio/imports":"Inbox","/studio/privacy":"Privacy","/sources":"Sources"}).map(([href,label])=><a key={href} href={href}>{label}</a>)}
</nav>{children}</body>
    </html>
  );
}
