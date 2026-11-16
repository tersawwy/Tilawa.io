import type { Job } from "../lib/types";

const TICKC = { w: "var(--amb)", b: "var(--red)" } as const;

/** Tiny Recitation Strip: a job's status at a glance in the sidebar and jobs list. */
export function MiniStrip({ job }: { job: Pick<Job, "durs" | "reps" | "ticks" | "prog"> }) {
  if (!job.durs || job.durs.length === 0) return <div className="mini dash" aria-hidden="true" />;
  const tot = job.durs.reduce((a, b) => a + b, 0);
  let cum = 0;
  const segs = job.durs.map((x, k) => {
    const filled = job.prog != null && (cum + x / 2) / tot <= job.prog;
    const cls = `${filled ? "f" : ""}${job.reps?.includes(k + 1) ? " rp" : ""}`.trim();
    cum += x;
    return <i key={k} className={cls} style={{ flex: `${x} 1 0` }} />;
  });
  return (
    <div className="mini" aria-hidden="true">
      {(job.ticks ?? []).map((t, i) => (
        <b key={i} style={{ left: `calc(${(t.t / tot) * 100}% - 1px)`, background: TICKC[t.kind] }} />
      ))}
      {segs}
    </div>
  );
}
