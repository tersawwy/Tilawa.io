import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type JobDetail } from "../lib/api";
import { fmtBytes } from "../lib/format";
import { useJobs } from "../lib/jobs";
import { STAGE_NAMES, STAGE_ORDER } from "../lib/runState";
import { Btn } from "../components/Btn";
import { Icon } from "../components/Icon";
import { Player } from "../components/Player";
import { Status, StatusPill } from "../components/Status";
import { TopBar } from "../components/TopBar";

/** One sentence on what happened, one on what to do. No stack traces here. */
function copy(code: string, free?: number): { title: string; body: string } {
  switch (code) {
    case "bad_url": return { title: "That isn’t a YouTube video link", body: "Paste the full address from the share button, then try again." };
    case "private_video": return { title: "This video can’t be opened", body: "It’s private, removed or limited to some regions. Try a different video." };
    case "no_network": return { title: "No internet connection", body: "Tilawa needs to reach YouTube and the footage library. Check your connection, then try again." };
    case "disk_full": return {
      title: "Not enough disk space",
      body: `${free != null ? `This Mac has ${fmtBytes(free)} free. ` : ""}Free up some space, or choose another output folder in Settings, then try again.`,
    };
    case "detection_failed": return { title: "Couldn’t tell which surah this is", body: "Open “I Know the Surah”, set the surah and ayahs yourself, and try again." };
    case "no_speech": return { title: "No recitation was heard", body: "Try a different start time, or a part of the video where the recitation begins." };
    default: return { title: "The video stopped before it finished", body: "Open the log for the details, then try again." };
  }
}

export function Failed({ job }: { job: JobDetail }) {
  const nav = useNavigate();
  const { refresh } = useJobs();
  const [log, setLog] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const c = copy(job.error?.code ?? "unknown", job.error?.free_bytes);
  const stages = job.stages ?? Object.fromEntries((job.events ?? []).filter((e) => e.type === "stage").map((e) => [e.id as string, e.state as string]));
  const failedAt = STAGE_ORDER.find((s) => stages[s] !== "done") ?? "render";

  const showLog = async () => setLog(job.log ?? (await api.log(job.id)));
  const retry = async () => {
    if (!job.req) return;
    setRetrying(true);
    try { const { id } = await api.startJob(job.req as never); refresh(); nav(`/job/${encodeURIComponent(id)}`); }
    finally { setRetrying(false); }
  };

  return (
    <>
      <TopBar>
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          <h1 className="h1">{job.title} {job.ref && <span className="mono" style={{ fontWeight: 500 }}>{job.ref}</span>}</h1>
          <StatusPill kind="fail">Failed</StatusPill>
        </div>
      </TopBar>
      <div style={{ display: "flex", gap: 40, flexWrap: "wrap", alignItems: "flex-start" }}>
        <Player empty="No video was made" />
        <div style={{ flex: "1 1 380px", minWidth: 0, maxWidth: 560, display: "flex", flexDirection: "column", gap: 20 }}>
          <div className="pn">
            <div className="msg">
              <span className="c-fail" style={{ paddingTop: 2 }}><Icon name="x" cls="ic20" /></span>
              <div style={{ display: "flex", flexDirection: "column", gap: 6, flex: 1 }} role="alert">
                <div className="h2">{c.title}</div>
                <div>{c.body}</div>
                <div style={{ display: "flex", gap: 12, alignItems: "center", marginTop: 8, flexWrap: "wrap" }}>
                  {job.req && <Btn kind="pri" icon="refresh" onClick={retry} dis={retrying}>Try Again</Btn>}
                  <Btn kind="ghost" icon="down" onClick={showLog}>Show Log</Btn>
                </div>
              </div>
            </div>
          </div>
          <div className="pn" style={{ padding: "8px 20px" }}>
            {STAGE_ORDER.map((id) => {
              const done = stages[id] === "done";
              const failed = id === failedAt;
              return (
                <div key={id} className="stg" style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <Status kind={done ? "ready" : failed ? "fail" : "queued"}>{STAGE_NAMES[id]}</Status>
                  <span className="mono t2" style={{ marginLeft: "auto" }}>{done ? "Done" : failed ? "Stopped here" : "Not reached"}</span>
                </div>
              );
            })}
          </div>
          {log != null && (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              <span className="lbl">Log</span>
              <div className="log" tabIndex={0} aria-label="Run log">{log || "The run wrote no log."}</div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
