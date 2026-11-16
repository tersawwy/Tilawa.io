import type { JobDetail } from "../lib/api";
import { TopBar } from "../components/TopBar";

/** Placeholder until step 4 (Review with the Recitation Strip). */
export function Review({ job }: { job: JobDetail }) {
  return (
    <>
      <TopBar>{job.id}</TopBar>
      <div className="s13 t2">The review screen is the next step.</div>
      {job.video && <video src={job.video} controls style={{ maxWidth: 252 }} />}
    </>
  );
}
