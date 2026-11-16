import { NavLink } from "react-router-dom";
import type { Job } from "../lib/types";
import { MiniStrip } from "./MiniStrip";
import { Status } from "./Status";

export function jobPath(j: Job): string {
  return `/job/${encodeURIComponent(j.id)}`;
}

export function JobRow({ job }: { job: Job }) {
  return (
    <NavLink to={jobPath(job)} className={({ isActive }) => `jr${isActive ? " on" : ""}`}>
      <div className="jr1">
        <span className="jt">{job.title}</span>
        <span className="mono jref">{job.ref}</span>
      </div>
      <div className="jr2">
        <Status kind={job.status}>{job.text}</Status>
      </div>
      <MiniStrip job={job} />
    </NavLink>
  );
}
