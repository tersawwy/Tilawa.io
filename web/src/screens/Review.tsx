import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type JobDetail } from "../lib/api";
import { fmtBytes } from "../lib/format";
import { adapt, type Issue, type QaJson, type Tick } from "../lib/qaAdapter";
import { SEEK_LEAD, segmentAt } from "../lib/stripTime";
import type { Settings, SurahInfo } from "../lib/types";
import { ArabicName } from "../components/ArabicName";
import { Btn } from "../components/Btn";
import { Icon } from "../components/Icon";
import { IssueRow } from "../components/IssueRow";
import { RecitationStrip } from "../components/RecitationStrip";
import { RegeneratePanel, type RegenHandle } from "../components/RegeneratePanel";
import { Status, StatusPill } from "../components/Status";
import { TopBar } from "../components/TopBar";
import { UploadControl } from "../components/UploadControl";
import { VideoPlayer, type PlayerHandle } from "../components/VideoPlayer";

export function Review({ job }: { job: JobDetail }) {
  const [surahs, setSurahs] = useState<SurahInfo[]>([]);
  const [settings, setSettings] = useState<Settings | null>(null);
  useEffect(() => { api.surahs().then(setSurahs).catch(() => {}); api.settings().then(setSettings).catch(() => {}); }, []);

  const qa = job.qa as QaJson | undefined;
  const model = useMemo(
    () => (qa ? adapt(qa, job.integrity ?? { ok: true, reason: null }, surahs) : null),
    [qa, job, surahs],
  );

  const player = useRef<PlayerHandle>(null);
  const regen = useRef<RegenHandle>(null);
  const [time, setTime] = useState(0);
  const [hl, setHl] = useState<number | null>(null);
  const [meta, setMeta] = useState<{ width: number; height: number; duration: number } | null>(null);
  const [menu, setMenu] = useState(false);
  const onTime = useCallback((t: number) => setTime(t), []);

  const strip = model?.strip ?? [];
  const seekSeg = useCallback((i: number) => { if (strip[i]) player.current?.seek(Math.max(0, strip[i].start - SEEK_LEAD), true); }, [strip]);
  const seekTick = (t: Tick) => player.current?.seek(Math.max(0, t.t - 2), true);

  // Space plays/pauses; ← / → move between ayahs. Typing in a field is left alone.
  const timeRef = useRef(time); timeRef.current = time;
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.closest("input, textarea, select, [role=combobox], [role=slider]") || e.metaKey || e.ctrlKey) return;
      if (e.key === " ") { e.preventDefault(); player.current?.toggle(); }
      else if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        const cur = segmentAt(strip, timeRef.current);
        seekSeg(Math.min(Math.max(cur + (e.key === "ArrowRight" ? 1 : -1), 0), strip.length - 1));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [strip, seekSeg]);

  if (!qa || !model) return (<><TopBar>{job.id}</TopBar><div className="s13 t2">This video has no check report.</div></>);

  const act = (i: Issue) => {
    if (i.action?.kind === "moment") player.current?.seek(i.t != null ? Math.max(0, i.t - 2) : 0, true);
    else regen.current?.open(i.action?.kind === "start" ? "start" : "surah");
  };
  const vk = model.verdict.kind;
  const pillText = vk === "ready" ? "Ready" : vk === "warn" ? "Ready, check warnings" : "Blocked";
  const dur = meta ? `${meta.duration.toFixed(1)} s` : model.audioSeconds ? `${model.audioSeconds.toFixed(1)} s` : "";
  const fileLine = [job.file, job.size_bytes ? fmtBytes(job.size_bytes) : null, dur, meta ? `${meta.width}×${meta.height}` : null].filter(Boolean).join(" · ");
  const title = model.surah?.name ?? job.id;
  const ref = model.surah ? `${model.surah.number}:${qa.ayahs[0]}${qa.ayahs.length > 1 ? `–${qa.ayahs[qa.ayahs.length - 1]}` : ""}` : "";

  return (
    <div style={{ display: "contents" }}>
      <TopBar
        extra={
          <>
            {settings?.tiktok_enabled && <UploadControl jobId={job.id} blockedReason={model.uploadBlockedReason} />}
            <a className={`btn ${vk === "block" ? "" : "pri"}`} href={job.video} download={job.file} title="Download MP4">
              <Icon name="download" /><span>Download MP4</span>
            </a>
            <div style={{ position: "relative" }}>
              <button className="btn icb" type="button" aria-haspopup="menu" aria-expanded={menu} aria-label="More actions"
                title="More actions: SRT and VTT export (not available yet)" onClick={() => setMenu((m) => !m)}>
                <Icon name="dots" />
              </button>
              {menu && (
                <div className="cmb" role="menu" style={{ position: "absolute", right: 0, top: "100%", marginTop: 4, width: 220, zIndex: 10 }}>
                  {["Export SRT", "Export VTT"].map((l) => (
                    <button key={l} type="button" role="menuitem" disabled style={{ opacity: 0.55, cursor: "not-allowed", justifyContent: "space-between" }}>
                      <span>{l}</span><span className="tag">Not available yet</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </>
        }
      >
        <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
          <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
            <h1 className="h1">{title} <span className="mono" style={{ fontWeight: 500 }}>{ref}</span></h1>
            <StatusPill kind={vk === "block" ? "block" : vk === "warn" ? "warn" : "ready"}>{pillText}</StatusPill>
          </div>
          <div className="s12 t2 mono">{fileLine}</div>
        </div>
      </TopBar>
      {vk === "block" && settings?.tiktok_enabled && (
        <div className="hint" style={{ marginTop: -12 }}><Icon name="ban" /><span>Upload is off until the blocking problem is fixed.</span></div>
      )}

      <div style={{ display: "flex", gap: 32, flexWrap: "wrap", alignItems: "flex-start" }}>
        {job.video && <VideoPlayer ref={player} src={job.video} onTime={onTime} onMeta={setMeta} />}

        <div className="pn" style={{ flex: "1 1 440px", minWidth: 0, maxWidth: 640, display: "flex", flexDirection: "column", gap: 14 }}>
          <div className="lbl">Verdict</div>
          <div className="vd" role="status"><Status kind={vk === "block" ? "block" : vk === "warn" ? "warn" : "ready"}>{model.verdict.text}</Status></div>

          <dl className="kv">
            <dt>Detected</dt>
            <dd>
              {model.candidates ? (
                <>{model.candidates.map((c, i) => <span key={c.surah}>{i > 0 && " or "}<span style={{ fontWeight: 500 }}>{c.name}</span> <span className="mono">({c.surah})</span></span>)}? <span className="t2">Not confirmed</span></>
              ) : model.surah ? (
                <><span style={{ fontWeight: 500 }}>{model.surah.name}</span> <span className="mono">({model.surah.number})</span>{" "}
                  <ArabicName text={model.surah.name_ar} /> · <span className="mono">{model.rangeText}</span></>
              ) : "—"}
            </dd>
            <dt>{model.manual ? "Surah" : "Confidence"}</dt>
            <dd className="mono">
              {model.manual ? <span style={{ fontFamily: "inherit" }}>Set by you</span>
                : model.confidence != null ? <>{model.confidence.toFixed(2)} <span className="t2">· margin {model.margin?.toFixed(2)}</span></> : "—"}
            </dd>
            <dt>Text integrity</dt>
            <dd>{model.integrity.ok
              ? <><Status kind="ready">Verified</Status> <span className="t2 s12">the text matches the Quran source</span></>
              : <><Status kind="block">Not verified</Status> <span className="t2 s12">{model.integrity.reason}</span></>}</dd>
          </dl>

          {model.candidates && (
            <div style={{ display: "flex", flexDirection: "column", gap: 8, padding: 12, border: "1px solid var(--b2)", borderRadius: 8 }}>
              <div style={{ fontWeight: 600 }}>Which surah is this?</div>
              <div className="s13 t2">The two best matches are close. Pick the one you recited and the video text follows it.</div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {model.candidates.map((c) => <Btn key={c.surah} onClick={() => regen.current?.open("surah")}>{c.name} {c.score.toFixed(2)}</Btn>)}
                <Btn kind="ghost" icon="down" onClick={() => regen.current?.open("surah")}>Choose Another Surah</Btn>
              </div>
            </div>
          )}

          <Section title="Blocking" n={model.blocking.length}>
            {model.blocking.map((i, k) => <IssueRow key={i.code + k} issue={i} highlighted={hl === k} onHover={(on) => setHl(on ? k : null)} onAction={act} />)}
          </Section>
          <Section title="Warnings" n={model.warnings.length}>
            {model.warnings.map((i, k) => { const idx = model.blocking.length + k;
              return <IssueRow key={i.code + k} issue={i} highlighted={hl === idx} onHover={(on) => setHl(on ? idx : null)} onAction={act} />; })}
          </Section>
        </div>
      </div>

      <RecitationStrip strip={model.strip} ticks={model.ticks} time={time} highlight={hl} onHover={setHl}
        onSeekSegment={seekSeg} onSeekTick={seekTick} />

      <RegeneratePanel ref={regen} req={job.req ?? null} surahs={surahs}
        initial={{ surah: qa.surah, start: qa.ayahs[0] ?? null, end: qa.ayahs[qa.ayahs.length - 1] ?? null }}
        defaultOpen={false} />
    </div>
  );
}

function Section({ title, n, children }: { title: string; n: number; children: React.ReactNode }) {
  return (
    <div>
      <div className="sh"><span>{title} ({n})</span><span className="rule" /></div>
      {n ? children : <div className="empty"><Status kind="pass">No problems found</Status></div>}
    </div>
  );
}
