import type { Job, Look, LookChoices, SetupStatus, Settings, SurahInfo } from "./types";

export interface JobRequest {
  url: string;
  start: string;             // mm:ss
  length: string;            // mm:ss
  surah?: number; start_ayah?: number; end_ayah?: number;
  look: Look;
}
export interface JobEvent { type: string; t?: number; [k: string]: unknown }
export interface JobDetail {
  id: string; state: "queued" | "running" | "done" | "failed" | "cancelled"; final_id?: string | null;
  title: string; ref: string; text?: string; stage?: string; stage_pct?: number; overall?: number;
  started_at?: number; error?: { code: string; message?: string; free_bytes?: number } | null;
  events: JobEvent[]; log?: string | null; stages?: Record<string, string>; req?: JobRequest | null;
  qa?: unknown; integrity?: { ok: boolean; reason: string | null }; video?: string; file?: string; size_bytes?: number | null;
}
export interface Probe { title: string; duration_s: number }

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json() as Promise<T>;
}

export const api = {
  jobs: () => j<Job[]>("/api/jobs"),
  looks: () => j<LookChoices>("/api/looks"),
  surahs: () => j<SurahInfo[]>("/api/surahs"),
  settings: () => j<Settings>("/api/settings"),
  saveSettings: (patch: Omit<Partial<Settings>, "keys"> & { keys?: Partial<Settings["keys"]> }) =>
    j<Settings>("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch) }),
  setup: () => j<SetupStatus>("/api/setup"),
  probe: (url: string) => j<Probe>(`/api/probe?url=${encodeURIComponent(url)}`),
  startJob: (req: JobRequest) => j<{ id: string }>("/api/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(req) }),
  job: (id: string) => j<JobDetail>(`/api/jobs/${encodeURIComponent(id)}`),
  cancel: (id: string) => j<{ ok: boolean }>(`/api/jobs/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
  log: async (id: string) => (await fetch(`/api/jobs/${encodeURIComponent(id)}/log`)).text(),
  downloadModels: () => j<{ started: string[] }>("/api/setup/models/download", { method: "POST" }),
  chooseFolder: () => j<{ path: string | null }>("/api/choose-folder", { method: "POST" }),
  acceptNotice: () => j<{ ok: boolean }>("/api/setup/accept", { method: "POST" }),
};
