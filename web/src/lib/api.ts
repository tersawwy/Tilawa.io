import type { Job, Look, SetupStatus, Settings, SurahInfo } from "./types";

export interface JobRequest {
  url: string;
  start: string;             // mm:ss
  length: string;            // mm:ss
  surah?: number; start_ayah?: number; end_ayah?: number;
  look: Look;
}
export interface Probe { title: string; duration_s: number }

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json() as Promise<T>;
}

export const api = {
  jobs: () => j<Job[]>("/api/jobs"),
  surahs: () => j<SurahInfo[]>("/api/surahs"),
  settings: () => j<Settings>("/api/settings"),
  saveSettings: (patch: Omit<Partial<Settings>, "keys"> & { keys?: Partial<Settings["keys"]> }) =>
    j<Settings>("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch) }),
  setup: () => j<SetupStatus>("/api/setup"),
  probe: (url: string) => j<Probe>(`/api/probe?url=${encodeURIComponent(url)}`),
  startJob: (req: JobRequest) => j<{ id: string }>("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(req) }),
  chooseFolder: () => j<{ path: string | null }>("/api/choose-folder", { method: "POST" }),
  acceptNotice: () => j<{ ok: boolean }>("/api/setup/accept", { method: "POST" }),
};
