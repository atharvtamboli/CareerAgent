import type { Metadata } from "next";

export const metadata: Metadata = { title: "Job alerts" };

export default function AlertsLayout({ children }: { children: React.ReactNode }) {
  return children;
}
