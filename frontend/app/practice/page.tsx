import { sectionTitle } from "@/lib/sections";
import Workspace from "../studio/workspace";

export const metadata = { title: sectionTitle("learning-plans") };
export default function Page() {
  return <Workspace section={["learning-plans"]} />;
}
