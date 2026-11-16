import { Link } from "react-router-dom";
import { useJobs } from "../lib/jobs";
import { jobPath } from "../components/JobRow";
import { Btn } from "../components/Btn";
import { MiniStrip } from "../components/MiniStrip";
import { Status } from "../components/Status";
import { TopBar } from "../components/TopBar";

export function Jobs() {
  const { jobs, loaded } = useJobs();
  return (
    <>
      <TopBar extra={<><Btn dis title="Not available yet">Batch Mode</Btn><span className="tag">Not available yet</span></>}>All Runs</TopBar>
      {loaded && jobs.length === 0 ? (
        <div className="pn" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ fontWeight: 500 }}>No videos yet</div>
          <div className="s13 t2">Finished videos show up here, along with their checks and logs. <Link to="/" style={{ color: "var(--ac)" }}>Make the first one.</Link></div>
        </div>
      ) : (
        <div className="pn" style={{ padding: 0, overflow: "hidden" }}>
          {jobs.map((j) => (
            <div className="jt-row" key={j.id}>
              <div style={{ flex: "0 0 150px" }}><div className="jt">{j.title}</div><div className="mono jref">{j.ref}</div></div>
              <div style={{ flex: "0 0 190px" }}><Status kind={j.status}>{j.text}</Status></div>
              <div style={{ flex: "1 1 220px", minWidth: 160 }}><MiniStrip job={j} /></div>
              <div className="mono s12 t2" style={{ flex: "0 0 110px" }}>{j.startedAt ?? "—"}</div>
              <div className="mono s12 t2" style={{ flex: "0 0 120px" }}>{j.duration ?? "—"} · {j.size ?? "—"}</div>
              <div style={{ flex: "0 0 80px", textAlign: "right" }}>
                {j.status === "fail" ? <Btn to={jobPath(j)} kind="sm ghost">Show Log</Btn> : <Btn to={jobPath(j)} kind="sm">Open</Btn>}
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="s13 t2">Each strip shows the ayahs of that run, with amber and red marks where the checks found something.</div>
    </>
  );
}
