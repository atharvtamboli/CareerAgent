"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const items = {
  "/": "Journey",
  "/account": "Account",
  "/profile": "Profile",
  "/matches": "Matches",
  "/alerts": "Job alerts",
  "/openings": "Openings",
  "/tracker": "Applications",
  "/agenda": "Agenda",
  "/practice": "Coach",
  "/studio/imports": "Inbox",
  "/studio/privacy": "Privacy",
  "/sources": "Sources",
};

export function CareerNav() {
  const pathname = usePathname();
  return (
    <nav className="career-nav" aria-label="Career workspace">
      {Object.entries(items).map(([href, label]) => (
        <Link key={href} href={href} aria-current={pathname === href ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}
