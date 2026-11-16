/** 0:24 style time. */
export function fmt(t: number): string {
  const m = Math.floor(t / 60);
  const s = Math.floor(t - 60 * m);
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function fmtBytes(n: number): string {
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} GB`;
  if (n >= 1e6) return `${Math.round(n / 1e6)} MB`;
  return `${Math.round(n / 1e3)} KB`;
}

/** "mm:ss" or "h:mm:ss" -> seconds, or null when malformed. */
export function parseClock(v: string): number | null {
  const m = /^(?:(\d+):)?(\d{1,2}):(\d{2})$/.exec(v.trim());
  if (!m) return null;
  const [h, mi, s] = [Number(m[1] ?? 0), Number(m[2]), Number(m[3])];
  if (s > 59) return null;
  return h * 3600 + mi * 60 + s;
}

/** seconds -> "mm:ss" ("h:mm:ss" past an hour), the form the start/length fields take. */
export function toClock(sec: number): string {
  const s = Math.max(0, Math.round(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
