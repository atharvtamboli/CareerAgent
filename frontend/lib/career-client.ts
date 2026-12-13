import type { CareerData } from "./types";

export type Stage = "idle" | "file_selected" | "upload" | "analyzing" | "matching" | "ready" | "error";
export const maxBytes = 5 * 1024 * 1024;

export function validateSelection(files: FileList) {
  if (files.length !== 1) return "Choose just one PDF.";
  const file = files[0];
  if (!/\.pdf$/i.test(file.name) || (file.type && file.type !== "application/pdf"))
    return "Choose a PDF file.";
  if (!file.size) return "That file is empty. Choose another PDF.";
  if (file.size > maxBytes) return "Choose a PDF up to 5 MiB.";
  return null;
}

// A future client must resolve only when validated results are available.
// The simulator never receives files, file names or document bytes.
export interface CareerClient {
  load(): Promise<CareerData>;
}
export const demoClient: CareerClient = {
  async load() {
    const response = await fetch("/demo-profile", { credentials: "omit" });
    if (!response.ok) throw new Error("Demo temporarily unavailable");
    return response.json() as Promise<CareerData>;
  },
};
