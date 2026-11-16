import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type JobDetail } from "../lib/api";
import { fmt } from "../lib/format";
import { useJobs } from "../lib/jobs";
import { STAGE_NAMES, STAGE_ORDER, currentStage } from "../lib/runState";
import { useJobStream } from "../lib/useJobStream";
import { Btn, Kbd } from "../components/Btn";
import { Icon } from "../components/Icon";
import { Player } from "../components/Player";
import { StageProgress } from "../components/StageProgress";
import { TopBar } from "../components/TopBar";

export function Running({ job }: { job: JobDetail }) {
  const nav = useNavigate();
  const { refresh } = useJobs();
  const { state, ended } = useJobStream(job.id, true);
  const [confirming, setConfirming] = useState(false);
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => { const t = setInterval(() => setNow(Date.now() / 1000), 1000); return () => clearInterval(t); }, []);

  const elapsed = job.started_at ? Math.max(0, now - job.started_at) : 0;
  const cur = currentStage(state);
  const startedClock = job.started_at ? new Date(job.started_at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false }) : "";
  const left = state.overall >= 0.2 && elapsed >= 20 && state.overall < 1 ? (elapsed * (1 - state.overall)) / state.overall : null;
  const leftText = left == null ? "" : left < 75 ? " · about a minute left" : ` · about ${Math.round(left / 60)} minutes left`;

  // Hand over to the right screen when the run ends
  useEffect(() => {
    if (!ended) return;
    refresh();
    // The file is renamed after the "done" event, so ask the server for the final id:
    // /job/:id redirects done jobs to it and shows the failure screen for failed ones.
    if (state.cancelled) nav("/", { replace: true });
    else nav(`/job/${encodeURIComponent(job.id)}`, { replace: true, state: { reload: Date.now() } });
  }, [ended]); // eslint-disable-line react-hooks/exhaustive-deps

  const pastHalfway = cur === "render" && state.stages.render.pct > 50;
  const askCancel = () => (pastHalfway ? setConfirming(true) : void stop());
  const stop = async () => { await api.cancel(job.id).catch(() => {}); refresh(); };
  const askRef = useRef(askCancel);
  askRef.current = askCancel;
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { if (confirming) setConfirming(false); else askRef.current(); } };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [confirming]);

  const title = job.title;
  const queued = !state.started && state.queuedAhead != null;

  return (
    <>
      <TopBar>
        <div>
          <h1 className="h1">{title} {job.ref && <span className="mono" style={{ fontWeight: 500 }}>{job.ref}</span>}</h1>
          <div className="s13 t2">{queued ? "Waiting in line" : "Generating video"}</div>
        </div>
      </TopBar>
      <div style={{ display: "flex", gap: 40, flexWrap: "wrap", alignItems: "flex-start" }}>
        <Player skeleton />
        <div style={{ flex: "1 1 380px", minWidth: 0, maxWidth: 520, display: "flex", flexDirection: "column", gap: 20 }}>
          <div className="pn" style={{ padding: "20px 20px 8px" }}>
            <div className="s13 t2" style={{ marginBottom: 12 }} aria-live="polite">
              {queued
                ? `Waiting for ${state.queuedAhead === 1 ? "1 video" : `${state.queuedAhead} videos`} to finish first`
                : `Started ${startedClock} · ${fmt(elapsed)} elapsed${leftText}`}
            </div>
            {STAGE_ORDER.map((id) => {
              const s = state.stages[id];
              const secs = s.startT != null ? (s.endT ?? state.lastT) - s.startT : null;
              return (
                <StageProgress key={id} name={STAGE_NAMES[id]} kind={s.state} pct={s.pct}
                  detail={s.state === "done" ? doneText(id) : s.state === "wait" ? "" : s.detail}
                  right={secs != null ? fmt(secs) : ""} />
              );
            })}
          </div>
          {confirming ? (
            <div className="pn" role="alertdialog" aria-label="Stop this video?" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div style={{ fontWeight: 600 }}>Stop this video?</div>
              <div className="s13 t2">Rendering is more than halfway done. Stopping now throws that work away.</div>
              <div style={{ display: "flex", gap: 12 }}>
                <Btn onClick={() => { setConfirming(false); void stop(); }} icon="close">Stop Video</Btn>
                <Btn kind="pri" onClick={() => setConfirming(false)}>Keep Going</Btn>
              </div>
            </div>
          ) : (
            <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
              <Btn icon="close" onClick={askCancel} title="Cancel (Esc)" trail={<Kbd>Esc</Kbd>}>Cancel</Btn>
              <span className="hint"><Icon name="info" /><span>
                Past halfway, Cancel asks before it stops. You can set up another video while this one runs.</span></span>
            </div>
          )}
        </div>
      </div>
    </>
  );
}

const doneText = (id: string) =>
  id === "source" ? "Downloaded the recitation" : id === "sync" ? "Matched every word to the audio" : "Video is ready";
