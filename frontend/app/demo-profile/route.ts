import { sample } from "@/lib/mock-data";

// Built once as a public sample. This route only serves synthetic data.
export const dynamic = "force-static";

export function GET() {
  return Response.json(sample);
}
