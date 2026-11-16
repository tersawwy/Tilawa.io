import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { fmtBytes } from "../lib/format";
import { useSetup } from "../lib/setup";
import { Btn } from "../components/Btn";
import { Icon } from "../components/Icon";

export function FirstRun() {
  const nav = useNavigate();
  const { setup, refresh } = useSetup();
  const [accepted, setAccepted] = useState<boolean | null>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const ok = accepted ?? setup?.accepted_notice ?? false;

  const accept = async (v: boolean) => { setAccepted(v); if (v) await api.acceptNotice().catch(() => {}); };
  const copy = async (cmd: string) => { await navigator.clipboard?.writeText(cmd).catch(() => {}); setCopied(cmd); setTimeout(() => setCopied(null), 1500); };
  const check = () => { setChecking(true); refresh(); setTimeout(() => setChecking(false), 600); };
  const left = setup?.models.reduce((a, m) => a + (m.ready ? 0 : m.size_bytes - m.done_bytes), 0) ?? 0;
  const downloading = setup?.models.some((m) => !m.ready && m.done_bytes > 0) ?? false;
  const depsOk = setup?.deps.filter((d) => d.ok).length ?? 0;

  return (
    <div className="app">
      <div style={{ flex: "1 1 560px", maxWidth: 720, padding: "48px 32px", display: "flex", flexDirection: "column", gap: 20, margin: "0 auto 0 0" }}>
        <div>
          <h1 className="h1" style={{ fontSize: 28, lineHeight: "36px" }}>Set Up Tilawa</h1>
          <div className="s13 t2">Three quick checks before your first video. Nothing leaves this Mac except footage and Quran text requests.</div>
        </div>

        <section className="pn" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            {ok && <span className="c-ready"><Icon name="check" cls="ic20" /></span>}
            <h2 className="h2">Responsible Use</h2>
            {ok && <span className="s13 t2" style={{ marginLeft: "auto" }}>Accepted</span>}
          </div>
          <div className="s13 t2">Use only recitations you have permission to use. You are responsible for what you publish.</div>
          <label className="chk"><input type="checkbox" checked={ok} onChange={(e) => void accept(e.target.checked)} /><span>I understand</span></label>
        </section>

        <section className="pn" style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <h2 className="h2">Tools</h2>
            <span className="s13 t2" style={{ marginLeft: "auto" }}>{setup ? `${depsOk} of ${setup.deps.length} ready` : "Checking…"}</span>
            <Btn kind="sm" icon="refresh" onClick={check} dis={checking}>Check Again</Btn>
          </div>
          {setup?.deps.map((d) => (
            <div className="dep" key={d.id}>
              <span className={d.ok ? "c-ready" : "c-fail"}><Icon name={d.ok ? "check" : "x"} cls="ic20" /></span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 500 }}>{d.label}</div>
                <div className="s13 t2">{d.detail}</div>
                {!d.ok && d.fix && (
                  <div className="code"><code>{d.fix}</code>
                    <Btn kind="sm" icon="copy" aria={`Copy command: ${d.fix}`} onClick={() => void copy(d.fix!)}>{copied === d.fix ? "Copied" : "Copy"}</Btn>
                  </div>
                )}
              </div>
            </div>
          ))}
        </section>

        <section className="pn" style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <h2 className="h2">Models</h2>
            <span className="s13 t2" style={{ marginLeft: "auto" }}>{left === 0 ? "All downloaded" : downloading ? `Downloading, ${fmtBytes(left)} left` : `${fmtBytes(left)} to download`}</span>
            {left > 0 && !downloading && <Btn kind="sm pri" icon="download" onClick={() => { void api.downloadModels().then(refresh); }}>Download Models</Btn>}
          </div>
          {setup?.models.map((m) => {
            const pct = m.size_bytes ? Math.min(100, Math.round((m.done_bytes / m.size_bytes) * 100)) : 0;
            const done = m.ready;
            return (
              <div className="stg" key={m.id}>
                <div className="stg-h">
                  <span className={`st ${done ? "c-ready" : "c-run"}`}><Icon name={done ? "check" : "clock"} /></span>
                  <span>{m.label}</span><span className="r mono s13 t2">{fmtBytes(m.size_bytes)}</span>
                </div>
                <div className="pbar" role="progressbar" aria-valuenow={done ? 100 : pct} aria-valuemin={0} aria-valuemax={100} aria-label={m.label}><i style={{ width: `${done ? 100 : pct}%` }} /></div>
                <div className="s13 t2 mono">{done ? "Done" : pct > 0 ? `${pct}% · ${fmtBytes(m.size_bytes - m.done_bytes)} left` : "Not downloaded"}</div>
              </div>
            );
          })}
        </section>

        <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
          <Btn kind="pri" dis={!ok} onClick={() => nav("/")}>Open Tilawa</Btn>
          <span className="hint"><Icon name="info" /><span>
            {ok ? "You can look around while models download. Generate Video stays off until they finish." : "Tick “I understand” to continue."}</span></span>
        </div>
      </div>
    </div>
  );
}
