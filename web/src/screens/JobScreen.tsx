import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { api, type JobDetail } from "../lib/api";
import { Failed } from "./Failed";
import { Running } from "./Running";
import { Review } from "./Review";
import { TopBar } from "../components/TopBar";

/** /job/:id → the screen for that job's state: running, failed or ready for review. */
export function JobScreen() {
  const { id = "" } = useParams();
  const nav = useNavigate();
  const loc = useLocation();
  const [job, setJob] = useState<JobDetail | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    setJob(null); setMissing(false);
    api.job(id).then((j) => {
      if (j.final_id && j.state === "done") nav(`/job/${encodeURIComponent(j.final_id)}`, { replace: true });
      else setJob(j);
    }).catch(() => setMissing(true));
  }, [id, nav, loc.state]);

  if (missing) return (<><TopBar>Video not found</TopBar><div className="s13 t2">This video isn’t in the output folder any more.</div></>);
  if (!job) return (<><TopBar>Loading…</TopBar></>);
  if (job.state === "queued" || job.state === "running") return <Running job={job} />;
  if (job.state === "failed") return <Failed job={job} />;
  return <Review job={job} />;
}
