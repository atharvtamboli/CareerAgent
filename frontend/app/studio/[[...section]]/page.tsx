import type { Metadata } from "next";
import { sectionTitle } from "@/lib/sections";
import Workspace from "../workspace";

type Props = { params: Promise<{ section?: string[] }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { section = [] } = await params;
  return { title: sectionTitle(section[0]) };
}

export default async function Page({ params }: Props) {
  const { section = [] } = await params;
  return <Workspace key={JSON.stringify(section)} section={section} />;
}
