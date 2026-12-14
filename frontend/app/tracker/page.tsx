import { sectionTitle } from "@/lib/sections";
import Workspace from "../studio/workspace";

export const metadata = { title: sectionTitle("applications") };
export default function Page() {
  return <Workspace section={["applications"]} />;
}
