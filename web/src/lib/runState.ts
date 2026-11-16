import type { JobEvent } from "./api";

export type StageId = "source" | "sync" | "render";
export interface StageState { state: "wait" | "run" | "done"; pct: number; detail: string; startT?: number; endT?: number }
export interface RunState {
  stages: Record<StageId, StageState>;
  overall: number;
  queuedAhead: number | null;
  started: boolean;
  done: { id: string; size_bytes: number; duration_s: number | null } | null;
  error: { code: string; message?: string; free_bytes?: number } | null;
  cancelled: boolean;
  lastT: number;
}

export const STAGE_NAMES: Record<StageId, string> = { source: "Sourcing", sync: "Listening and Syncing", render: "Rendering" };
export const STAGE_ORDER: StageId[] = ["source", "sync", "render"];

const blank = (): RunState => ({
  stages: {
    source: { state: "wait", pct: 0, detail: "" },
    sync: { state: "wait", pct: 0, detail: "" },
    render: { state: "wait", pct: 0, detail: "" },
  },
  overall: 0, queuedAhead: null, started: false, done: null, error: null, cancelled: false, lastT: 0,
});

/** Fold the event stream into what the Running screen shows. Pure: replaying the
 *  same events always gives the same state. */
export function reduce(events: JobEvent[]): RunState {
  const r = blank();
  for (const e of events) {
    r.lastT = e.t ?? r.lastT;
    switch (e.type) {
      case "queued": r.queuedAhead = e.ahead as number; break;
      case "started": r.started = true; r.queuedAhead = null; break;
      case "stage": {
        const s = r.stages[e.id as StageId];
        if (e.state === "start") { s.state = "run"; s.startT = e.t; }
        else { s.state = "done"; s.pct = 100; s.endT = e.t; }
        break;
      }
      case "progress": {
        const s = r.stages[e.stage as StageId];
        if (s.state !== "done") { s.state = "run"; s.pct = e.pct as number; s.detail = (e.detail as string) || s.detail; }
        r.overall = (e.overall as number) ?? r.overall;
        break;
      }
      case "done": r.done = { id: e.id as string, size_bytes: e.size_bytes as number, duration_s: (e.duration_s as number) ?? null }; r.overall = 1; break;
      case "error": r.error = { code: e.code as string, message: e.message as string | undefined, free_bytes: e.free_bytes as number | undefined }; break;
      case "cancelled": r.cancelled = true; break;
    }
  }
  return r;
}

export function currentStage(r: RunState): StageId {
  return STAGE_ORDER.find((s) => r.stages[s].state === "run") ?? STAGE_ORDER.filter((s) => r.stages[s].state === "done").pop() ?? "source";
}
