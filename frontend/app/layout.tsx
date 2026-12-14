import "@fontsource/jersey-10/latin-400.css";
import "@fontsource-variable/dm-sans";
import "./globals.css";
import "./dashboard.css";
import type { Metadata, Viewport } from "next";
import { CareerNav } from "@/components/CareerNav";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: { default: "JobBloom • Pixel Career Journey", template: "%s · JobBloom" },
  description:
    "Explore a sample career path, find opportunities and build a portfolio in JobBloom’s pixel world.",
};
export const viewport: Viewport = { themeColor: "#fffae8", colorScheme: "light" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <CareerNav />
        {children}
      </body>
    </html>
  );
}
