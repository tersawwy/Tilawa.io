import { useEffect, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { fmtBytes } from "../lib/format";
import { useSetup } from "../lib/setup";
import type { AspectOpt, BackgroundOpt, LookChoices, Settings, StyleOpt, TextThemeOpt } from "../lib/types";
import { Btn } from "../components/Btn";
import { Field, Input } from "../components/Field";
import { Icon } from "../components/Icon";
import { SegmentedControl } from "../components/SegmentedControl";
import { Status } from "../components/Status";
import { TopBar } from "../components/TopBar";

function Row({ label, sub, children }: { label: string; sub: string; children: ReactNode }) {
  return (
    <div className="setr">
      <div><div style={{ fontWeight: 500 }}>{label}</div><div className="s12 t2">{sub}</div></div>
      <div style={{ display: "flex", flexDirection: "column", gap: 10, maxWidth: 480 }}>{children}</div>
    </div>
  );
}

export function SettingsScreen() {
  const nav = useNavigate();
  const { setup, refresh } = useSetup();
  const [s, setS] = useState<Settings | null>(null);
  const [edited, setEdited] = useState<{ footage_pixabay?: string; footage_pexels?: string }>({});
  const [saved, setSaved] = useState<"idle" | "saving" | "saved" | "failed">("idle");
  const [checking, setChecking] = useState(false);
  const [choices, setChoices] = useState<LookChoices | null>(null);
  useEffect(() => { api.looks().then(setChoices).catch(() => {}); }, []);
  const loaded = useRef(false);
  const lastSaved = useRef<string>("");
  const snapshot = (x: Settings, e: typeof edited) => JSON.stringify([x.output_dir, x.look, x.tiktok_enabled, e]);

  useEffect(() => { api.settings().then((x) => { lastSaved.current = snapshot(x, {}); setS(x); loaded.current = true; }).catch(() => setSaved("failed")); }, []);

  // Esc closes (leaves whatever is saved)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") nav(-1); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [nav]);

  // Autosave after a short pause
  useEffect(() => {
    if (!loaded.current || !s) return;
    if (snapshot(s, edited) === lastSaved.current) return;   // nothing changed
    setSaved("saving");
    const t = setTimeout(() => {
      api.saveSettings({ output_dir: s.output_dir, look: s.look, tiktok_enabled: s.tiktok_enabled, keys: edited })
        .then(() => { lastSaved.current = snapshot(s, {}); setSaved("saved"); setEdited({}); })
        .catch(() => setSaved("failed"));
    }, 500);
    return () => clearTimeout(t);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [s?.output_dir, s?.look, s?.tiktok_enabled, edited]);

  if (!s) {
    return (<><TopBar>Settings</TopBar><div className="s13 t2">{saved === "failed" ? "Couldn't load settings. Check that the Tilawa server is running." : "Loading settings…"}</div></>);
  }
  const keyVal = (k: "footage_pixabay" | "footage_pexels") => edited[k] ?? s.keys[k];
  const chooseFolder = async () => { const r = await api.chooseFolder().catch(() => null); if (r?.path) setS({ ...s, output_dir: r.path }); };
  const check = async () => { setChecking(true); refresh(); setTimeout(() => setChecking(false), 600); };

  return (
    <>
      <TopBar
        settings={false}
        extra={
          <>
            <span className="hint" aria-live="polite">
              {saved === "saving" && "Saving…"}
              {saved === "saved" && <><Icon name="check" /> Saved on this Mac</>}
              {saved === "failed" && <span className="err">Couldn't save</span>}
            </span>
            <Btn kind="pri" title="Close (Esc)" onClick={() => nav(-1)}>Done</Btn>
          </>
        }
      >
        Settings
      </TopBar>

      <div style={{ maxWidth: 760 }}>
        <Row label="API Keys" sub="Optional. Used to fetch nature footage.">
          <Field label="Pixabay footage key">
            <Input value={keyVal("footage_pixabay")} mono label="Pixabay footage key" placeholder="Paste a key" autoComplete="off"
              onChange={(v) => setEdited((e) => ({ ...e, footage_pixabay: v }))} />
          </Field>
          <Field label="Pexels footage key (second choice)">
            <Input value={keyVal("footage_pexels")} mono label="Pexels footage key" placeholder="Paste a key" autoComplete="off"
              onChange={(v) => setEdited((e) => ({ ...e, footage_pexels: v }))} />
          </Field>
          <div className="hint"><Icon name="info" /><span>Stored only on this Mac. Without a key, Tilawa draws generated footage instead.</span></div>
        </Row>

        <Row label="Output Folder" sub="Where finished videos and their checks are saved.">
          <div style={{ display: "flex", gap: 8 }}>
            <Input value={s.output_dir} mono label="Output folder" onChange={(v) => setS({ ...s, output_dir: v })} />
            <Btn icon="folder" onClick={chooseFolder}>Choose Folder</Btn>
          </div>
          {setup && <div className="hint">{fmtBytes(setup.free_bytes)} free on this Mac</div>}
        </Row>

        <Row label="Default Look" sub="Used for every new video until you change it.">
          <div className="row2">
            <Field label="Style"><SegmentedControl<StyleOpt> label="Default style" options={["Mushaf", "Word-pop"]} value={s.look.style} onChange={(v) => setS({ ...s, look: { ...s.look, style: v } })} /></Field>
            <Field label="Aspect"><SegmentedControl<AspectOpt> label="Default aspect" options={["Portrait", "Landscape"]} value={s.look.aspect} onChange={(v) => setS({ ...s, look: { ...s.look, aspect: v } })} /></Field>
          </div>
          <Field label="Text Theme">
            <SegmentedControl<TextThemeOpt> label="Default text theme" options={(choices?.text_themes ?? [{ label: "Classic" }]).map((t) => t.label)}
              value={s.look.text_theme} onChange={(v) => setS({ ...s, look: { ...s.look, text_theme: v } })} />
          </Field>
          <Field label="Background"><SegmentedControl<BackgroundOpt> label="Default background" options={["Nature footage", "Source video, blurred"]} value={s.look.background} onChange={(v) => setS({ ...s, look: { ...s.look, background: v } })} /></Field>
        </Row>

        <Row label="TikTok Upload" sub="Off by default.">
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <button className="tg" type="button" role="switch" aria-checked={s.tiktok_enabled} aria-label="TikTok upload"
              onClick={() => setS({ ...s, tiktok_enabled: !s.tiktok_enabled })}><i /></button>
            <span style={{ fontWeight: 500 }}>Upload to TikTok</span>
            <span className="tag">Experimental</span>
            <span className="t2 s13">{s.tiktok_enabled ? "On" : "Off"}</span>
          </div>
          <div className="s13 t2">
            Automated posting may break TikTok’s terms of service. You are responsible for what you publish.
            When this is on, privacy starts as Private and every upload asks you to confirm first.
          </div>
        </Row>

        <Row label="Setup" sub="Tools and models Tilawa needs.">
          {setup ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }} className="s13">
              {setup.deps.map((d) => (
                <span key={d.id}><Status kind={d.ok ? "ready" : "fail"}>{d.ok ? `${d.label} found` : `${d.label} missing`}</Status></span>
              ))}
              {setup.models.map((m) => (
                <span key={m.id}>
                  <Status kind={m.ready ? "ready" : "run"}>{m.ready ? `${m.label} ready` : `${m.label} not downloaded`}</Status>{" "}
                  <span className="mono t2">{fmtBytes(m.size_bytes)}</span>
                </span>
              ))}
            </div>
          ) : <span className="s13 t2">Checking…</span>}
          <div><Btn kind="sm" icon="refresh" onClick={check} dis={checking}>Check Again</Btn></div>
        </Row>
      </div>
    </>
  );
}
