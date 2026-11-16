import { useState } from "react";
import { Btn, Kbd } from "./Btn";
import { JobRow } from "./JobRow";
import { Icon } from "./Icon";
import type { Job } from "../lib/types";

export function Sidebar({ jobs, loaded }: { jobs: Job[]; loaded: boolean }) {
  const [open, setOpen] = useState(false);
  const empty = loaded && jobs.length === 0;
  return (
    <aside className={`side${open ? " open" : ""}`}>
      <div className="side-h">
        <h2 className="h2 sm">Jobs</h2>
        <div style={{ display: "flex", gap: 8 }}>
          <button
            className="btn sm side-toggle"
            type="button"
            aria-expanded={open}
            aria-controls="jobs-list"
            onClick={() => setOpen((o) => !o)}
          >
            <Icon name={open ? "down" : "right"} />
            <span>Show Jobs</span>
          </button>
          <Btn to="/" kind="sm" icon="plus" title="New video (⌘N)" trail={<Kbd>⌘N</Kbd>}>New</Btn>
        </div>
      </div>
      {empty ? (
        <div className="side-empty" style={{ padding: "24px 12px", display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ fontWeight: 500 }}>No videos yet</div>
          <div className="s13 t2">Finished videos show up here, along with their checks and logs.</div>
        </div>
      ) : (
        <nav id="jobs-list" className="jobs" aria-label="Jobs">
          {jobs.slice(0, 8).map((j) => <JobRow key={j.id} job={j} />)}
        </nav>
      )}
      {!empty && jobs.length > 0 && (
        <div className="side-f">
          <Btn to="/jobs" kind="ghost sm" icon="film">See All Runs</Btn>
        </div>
      )}
    </aside>
  );
}
