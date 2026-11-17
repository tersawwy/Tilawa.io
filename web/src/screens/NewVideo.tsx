import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type Probe } from "../lib/api";
import { fmt, parseClock, toClock } from "../lib/format";
import { checkRange } from "../lib/surah";
import { setupBlocker, useSetup } from "../lib/setup";
import { useJobs } from "../lib/jobs";
import { looksLikeYouTube } from "../lib/youtube";
import type { AspectOpt, BackgroundOpt, Look, LookChoices, MoodOpt, StyleOpt, SurahInfo, TextThemeOpt } from "../lib/types";
import { Btn, Kbd } from "../components/Btn";
import { Field, Input } from "../components/Field";
import { Icon } from "../components/Icon";
import { Player } from "../components/Player";
import { SegmentedControl } from "../components/SegmentedControl";
import { SurahPicker } from "../components/SurahPicker";
import { TopBar } from "../components/TopBar";

const FALLBACK_MOODS = ["Auto", "Rain", "Mountains", "Sky", "Ocean", "Forest"];
const FALLBACK_THEMES = [{ id: "classic", label: "Classic", color: "#FFFFFF", accent: "#D8B46A" }];
const DEFAULT_LOOK: Look = { style: "Mushaf", aspect: "Portrait", background: "Nature footage", mood: "Auto", text_theme: "Classic" };

export function NewVideo() {
  const nav = useNavigate();
  const { refresh } = useJobs();
  const { setup } = useSetup();

  // Source
  const [url, setUrl] = useState("");
  const [start, setStart] = useState("00:00");
  const [length, setLength] = useState("00:58");
  const [probe, setProbe] = useState<Probe | null>(null);
  const [probeState, setProbeState] = useState<"idle" | "loading" | "failed">("idle");

  // "I know the surah"
  const [surahOpen, setSurahOpen] = useState(false);
  const [surahs, setSurahs] = useState<SurahInfo[]>([]);
  const [surah, setSurah] = useState<SurahInfo | null>(null);
  const [startAyah, setStartAyah] = useState("");
  const [endAyah, setEndAyah] = useState("");

  // Look
  const [look, setLook] = useState<Look>(DEFAULT_LOOK);
  const [choices, setChoices] = useState<LookChoices | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Saved default look
  useEffect(() => { api.settings().then((s) => setLook(s.look)).catch(() => {}); api.looks().then(setChoices).catch(() => {}); }, []);
  useEffect(() => { if (surahOpen && surahs.length === 0) api.surahs().then(setSurahs).catch(() => {}); }, [surahOpen, surahs.length]);

  // Check the link once it looks right (debounced)
  const urlOk = looksLikeYouTube(url.trim());
  useEffect(() => {
    setProbe(null);
    if (!urlOk) { setProbeState("idle"); return; }
    setProbeState("loading");
    const t = setTimeout(() => {
      api.probe(url.trim()).then((p) => { setProbe(p); setProbeState("idle"); }).catch(() => setProbeState("failed"));
    }, 600);
    return () => clearTimeout(t);
  }, [url, urlOk]);

  const startS = parseClock(start);
  const lenS = parseClock(length);
  const range = checkRange(surah, startAyah, endAyah);

  // Validation → what the hints say, and why Generate is off
  const urlError = url.trim() !== "" && !urlOk ? "That isn't a YouTube video link. Paste the full address from the share button." : null;
  const startError = startS == null ? "Use mm:ss, for example 01:10." : null;
  const lenError = lenS == null || lenS < 5 ? "Use mm:ss, at least 00:05." : lenS > 180 ? "Clips can be up to 03:00 long." : null;
  const fitError = probe && startS != null && lenS != null && startS + lenS > probe.duration_s
    ? `The video is ${toClock(probe.duration_s)} long. Choose a start and length that fit.` : null;

  const reason: string | null =
    setupBlocker(setup)
    ?? (url.trim() === "" ? "Paste a YouTube link to continue"
      : urlError ? "Fix the YouTube link to continue"
      : startError ? "Fix the start time to continue"
      : lenError ? "Fix the clip length to continue"
      : fitError ? "Fix the start time or length to continue"
      : surahOpen && !surah ? "Choose a surah, or close “I Know the Surah” to detect it"
      : surahOpen && range.startError ? "Fix the start ayah to continue"
      : surahOpen && range.endError ? "Fix the end ayah to continue"
      : null);

  const generate = async () => {
    if (reason || busy) return;
    setBusy(true); setError(null);
    try {
      const { id } = await api.startJob({
        url: url.trim(), start, length,
        ...(surahOpen && surah ? { surah: surah.number, start_ayah: Number(startAyah), end_ayah: Number(endAyah) } : {}),
        look,
      });
      refresh();
      nav(`/job/${encodeURIComponent(id)}`);
    } catch {
      setError("Couldn't start the video. Check that the Tilawa server is still running, then try again.");
    } finally {
      setBusy(false);
    }
  };

  // ⌘↵ generate
  const genRef = useRef(generate);
  genRef.current = generate;
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.metaKey && e.key === "Enter") { e.preventDefault(); void genRef.current(); } };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const setL = <K extends keyof Look>(k: K, v: Look[K]) => setLook((l) => ({ ...l, [k]: v }));
  const themes = choices?.text_themes ?? FALLBACK_THEMES;
  const theme = themes.find((t) => t.label === look.text_theme) ?? themes[0];
  const suggestSoft = look.background === "Nature footage" && (choices?.bright_moods ?? []).includes(look.mood)
    && look.text_theme !== "Soft Contrast" && themes.some((t) => t.label === "Soft Contrast");
  const footageTag = look.background === "Nature footage" ? `Footage · ${look.mood}` : "Source video";
  const previewNote = `${look.aspect} · ${look.style} · ${look.background === "Nature footage" ? `Nature footage, ${look.mood}` : "Source video, blurred"} · ${look.text_theme}`;

  return (
    <>
      <TopBar>New Video</TopBar>
      <div style={{ display: "flex", gap: 40, flexWrap: "wrap", alignItems: "flex-start" }}>
        <div style={{ flex: "1 1 440px", minWidth: 0, maxWidth: 640, display: "flex", flexDirection: "column", gap: 24 }}>
          {/* 1 Source */}
          <section style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <h2 className="h2">Source</h2>
            <Field
              label="YouTube link"
              hint={urlError ?? (urlOk
                ? (probe ? `${probe.title} · ${toClock(probe.duration_s)}` : probeState === "loading" ? "Checking the link…" : probeState === "failed" ? "Couldn't check this link yet. You can still generate." : "Looks right.")
                : "Use the full address from the share button.")}
              hintKind={urlError ? "err" : probe ? "ok" : ""}
              hintIcon={urlError ? "x" : probe ? "check" : undefined}
            >
              <Input value={url} onChange={setUrl} placeholder="Paste a YouTube link" mono={url !== ""} err={!!urlError} label="YouTube link" />
            </Field>
            <div className="drop" aria-disabled="true">
              <Icon name="filearrow" cls="ic20" />
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 500 }}>Drop a recording here</div>
                <div className="s12">Use a file from this Mac instead of a link</div>
              </div>
              <span className="tag">Not available yet</span>
            </div>
            <div className="row2" style={{ maxWidth: 360 }}>
              <Field label="Start" hint={startError ?? "mm:ss"} hintKind={startError ? "err" : ""} hintIcon={startError ? "x" : undefined}>
                <Input value={start} onChange={setStart} mono err={!!startError} label="Start time" />
              </Field>
              <Field label="Length" hint={lenError ?? "mm:ss, default 58 s"} hintKind={lenError ? "err" : ""} hintIcon={lenError ? "x" : undefined}>
                <Input value={length} onChange={setLength} mono err={!!lenError} label="Clip length" />
              </Field>
            </div>
            {fitError && <div className="hint err" role="alert"><Icon name="x" /><span>{fitError}</span></div>}
            <ClipWindow duration={probe?.duration_s ?? null} start={startS} length={lenS} onStart={(s) => setStart(toClock(s))} />
          </section>

          {/* I know the surah */}
          <section style={{ display: "flex", flexDirection: "column", gap: 12, padding: "12px 0", borderTop: "1px solid var(--b)", borderBottom: "1px solid var(--b)" }}>
            <button
              type="button" className="btn ghost" aria-expanded={surahOpen} aria-controls="surah-body"
              onClick={() => setSurahOpen((o) => !o)}
              style={{ justifyContent: "flex-start", height: "auto", padding: "0 4px", gap: 8 }}
            >
              <span style={{ color: "var(--t2)" }}><Icon name={surahOpen ? "down" : "right"} /></span>
              <span className="h2 sm">I Know the Surah</span>
              <span className="s12 t2" style={{ fontWeight: 400 }}>Skip detection and set it yourself</span>
            </button>
            {surahOpen && (
              <div id="surah-body" style={{ display: "flex", flexDirection: "column", gap: 12, paddingLeft: 24 }}>
                <Field label="Surah">
                  <SurahPicker surahs={surahs} value={surah} onPick={(x) => { setSurah(x); if (x && startAyah === "") setStartAyah("1"); }} />
                </Field>
                <div className="row2" style={{ maxWidth: 360 }}>
                  <Field label="Start ayah" hint={surah ? range.startError : undefined} hintKind="err" hintIcon="x">
                    <Input value={startAyah} onChange={setStartAyah} mono err={!!surah && !!range.startError} label="Start ayah" />
                  </Field>
                  <Field label="End ayah" hint={surah ? range.endError : undefined} hintKind="err" hintIcon="x">
                    <Input value={endAyah} onChange={setEndAyah} mono err={!!surah && !!range.endError} label="End ayah" />
                  </Field>
                </div>
                {surah && !range.startError && !range.endError && (
                  <div className="hint ok"><Icon name="check" /><span>{surah.name} has {surah.ayahs} ayahs.</span></div>
                )}
              </div>
            )}
          </section>

          {/* 2 Look */}
          <section style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <h2 className="h2">Look</h2>
            <div className="row2">
              <Field label="Style"><SegmentedControl<StyleOpt> label="Style" options={["Mushaf", "Word-pop"]} value={look.style} onChange={(v) => setL("style", v)} /></Field>
              <Field label="Aspect"><SegmentedControl<AspectOpt> label="Aspect" options={["Portrait", "Landscape"]} value={look.aspect} onChange={(v) => setL("aspect", v)} /></Field>
            </div>
            <Field label="Background">
              <SegmentedControl<BackgroundOpt> label="Background" options={["Nature footage", "Source video, blurred"]} value={look.background} onChange={(v) => setL("background", v)} />
            </Field>
            {look.background === "Nature footage" && (
              <Field label="Mood"><SegmentedControl<MoodOpt> label="Mood" options={choices?.moods ?? FALLBACK_MOODS} value={look.mood} onChange={(v) => setL("mood", v)} /></Field>
            )}
            <Field label="Text Theme"
              hint={suggestSoft ? `${look.mood} footage is bright. Soft Contrast keeps the ayah easy to read.` : undefined} hintIcon="info">
              <SegmentedControl<TextThemeOpt> label="Text Theme" options={themes.map((t) => t.label)} value={look.text_theme} onChange={(v) => setL("text_theme", v)} />
            </Field>
            {suggestSoft && <div><Btn kind="sm" onClick={() => setL("text_theme", "Soft Contrast")}>Use Soft Contrast</Btn></div>}
            <div className="fl">
              <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <label className="lbl" htmlFor="credit">Credit line</label><span className="tag">Not available yet</span>
              </div>
              <input id="credit" className="in" type="text" disabled placeholder="Reciter — source" aria-label="Credit line" />
            </div>
          </section>

          {/* 3 Generate */}
          <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap", paddingTop: 4 }}>
            <Btn kind="pri" dis={!!reason || busy} onClick={generate} title="Generate Video (⌘↵)" trail={<Kbd>⌘↵</Kbd>}>Generate Video</Btn>
            {reason && <span className="hint"><Icon name="info" /><span>{reason}</span></span>}
            {error && <span className="hint err" role="alert"><Icon name="x" /><span>{error}</span></span>}
          </div>
        </div>

        <div style={{ flex: "0 0 auto", display: "flex", flexDirection: "column", gap: 10 }}>
          <span className="lbl">Preview</span>
          <Player time="0:00" total={length.startsWith("0") ? `0:${length.slice(3)}` : length} tag={footageTag} pop={look.style === "Word-pop"} landscape={look.aspect === "Landscape"} ink={theme.color} accent={theme.accent} />
          <div className="s12 t2">{previewNote}</div>
        </div>
      </div>
    </>
  );
}

/** A track the length of the video with a draggable window. Only drawn once the real
 *  duration is known; no decorative waveform. */
function ClipWindow({ duration, start, length, onStart }: { duration: number | null; start: number | null; length: number | null; onStart: (s: number) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  if (!duration) {
    return (
      <div className="fl"><span className="lbl">Clip window</span>
        <div className="track empty">Paste a link and the video’s length shows up here</div></div>
    );
  }
  const len = Math.min(length ?? 58, duration);
  const s = Math.min(Math.max(start ?? 0, 0), Math.max(duration - len, 0));
  const setFromX = (clientX: number, grab: number) => {
    const r = ref.current!.getBoundingClientRect();
    const t = ((clientX - r.left) / r.width) * duration - grab;
    onStart(Math.min(Math.max(t, 0), duration - len));
  };
  return (
    <div className="fl">
      <span className="lbl">Clip window</span>
      <div
        className="track" ref={ref}
        onPointerDown={(e) => { if (e.target === e.currentTarget) setFromX(e.clientX, len / 2); }}
      >
        <div
          className="win" tabIndex={0} role="slider" aria-label={`Clip window, ${toClock(len)} long`}
          aria-valuemin={0} aria-valuemax={Math.round(duration - len)} aria-valuenow={Math.round(s)} aria-valuetext={`Starts at ${toClock(s)}`}
          style={{ left: `${(s / duration) * 100}%`, width: `${Math.max((len / duration) * 100, 1.5)}%` }}
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId);
            const r = ref.current!.getBoundingClientRect();
            const grab = ((e.clientX - r.left) / r.width) * duration - s;
            const move = (ev: PointerEvent) => setFromX(ev.clientX, grab);
            const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
            window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
          }}
          onKeyDown={(e) => {
            const step = e.shiftKey ? 10 : 1;
            if (e.key === "ArrowLeft") { e.preventDefault(); onStart(Math.max(s - step, 0)); }
            if (e.key === "ArrowRight") { e.preventDefault(); onStart(Math.min(s + step, duration - len)); }
          }}
        />
      </div>
      <div className="ax" aria-hidden="true">
        {[0, 0.25, 0.5, 0.75, 1].map((m) => <span key={m}>{fmt(duration * m)}</span>)}
      </div>
    </div>
  );
}
