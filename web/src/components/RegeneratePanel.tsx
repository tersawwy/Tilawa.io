import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type JobRequest } from "../lib/api";
import { parseClock } from "../lib/format";
import { useJobs } from "../lib/jobs";
import { checkRange } from "../lib/surah";
import type { BackgroundOpt, SurahInfo } from "../lib/types";
import { Btn } from "./Btn";
import { Field, Input } from "./Field";
import { Icon } from "./Icon";
import { SegmentedControl } from "./SegmentedControl";
import { SurahPicker } from "./SurahPicker";

export interface RegenHandle { open: (focus?: "surah" | "start") => void }
interface Props { req: JobRequest | null; surahs: SurahInfo[]; initial: { surah: number | null; start: number | null; end: number | null }; defaultOpen: boolean }

/** "Regenerate With Changes": the override fields, background and start time, prefilled from this run. */
export const RegeneratePanel = forwardRef<RegenHandle, Props>(function RegeneratePanel({ req, surahs, initial, defaultOpen }, ref) {
  const nav = useNavigate();
  const { refresh } = useJobs();
  const [open, setOpen] = useState(defaultOpen);
  const [surah, setSurah] = useState<SurahInfo | null>(null);
  const [a, setA] = useState(initial.start != null ? String(initial.start) : "");
  const [b, setB] = useState(initial.end != null ? String(initial.end) : "");
  const [start, setStart] = useState(req?.start ?? "00:00");
  const [bg, setBg] = useState<BackgroundOpt>(req?.look.background ?? "Nature footage");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const surahId = "regen-surah", startId = "regen-start";

  useEffect(() => { if (initial.surah) setSurah(surahs.find((s) => s.number === initial.surah) ?? null); }, [surahs, initial.surah]);
  useImperativeHandle(ref, () => ({
    open: (focus) => {
      setOpen(true);
      setTimeout(() => {
        box.current?.scrollIntoView({ behavior: "smooth", block: "center" });
        document.getElementById(focus === "start" ? startId : surahId)?.focus();
      }, 50);
    },
  }));

  const range = checkRange(surah, a, b);
  const startErr = parseClock(start) == null ? "Use mm:ss, for example 01:10." : null;
  const reason = !req ? "The original link wasn’t saved for this video."
    : !surah ? "Choose a surah." : !range.ok ? "Fix the ayahs to continue." : startErr ? "Fix the start time to continue." : null;

  const go = async () => {
    if (reason || !req || !surah) return;
    setBusy(true); setErr(null);
    try {
      const { id } = await api.startJob({
        ...req, start, surah: surah.number, start_ayah: Number(a), end_ayah: Number(b), look: { ...req.look, background: bg },
      });
      refresh(); nav(`/job/${encodeURIComponent(id)}`);
    } catch { setErr("Couldn’t start the video. Check that the Tilawa server is still running."); }
    finally { setBusy(false); }
  };

  return (
    <div ref={box} id="override">
      <button className="btn ghost" type="button" aria-expanded={open} aria-controls="regen-body" onClick={() => setOpen((o) => !o)}>
        <Icon name={open ? "down" : "right"} /><span>Regenerate With Changes</span>
      </button>
      {open && (
        <div id="regen-body" className="pn" style={{ display: "flex", flexDirection: "column", gap: 16, marginTop: 8 }}>
          <div className="row2">
            <Field label="Surah"><SurahPicker id={surahId} surahs={surahs} value={surah} onPick={setSurah} /></Field>
            <Field label="Start ayah" hint={surah ? range.startError : undefined} hintKind="err" hintIcon="x">
              <Input value={a} onChange={setA} mono err={!!surah && !!range.startError} label="Start ayah" />
            </Field>
            <Field label="End ayah" hint={surah ? range.endError : undefined} hintKind="err" hintIcon="x">
              <Input value={b} onChange={setB} mono err={!!surah && !!range.endError} label="End ayah" />
            </Field>
            <Field label="Start time" hint={startErr ?? "mm:ss"} hintKind={startErr ? "err" : ""} hintIcon={startErr ? "x" : undefined}>
              <Input id={startId} value={start} onChange={setStart} mono err={!!startErr} label="Start time" />
            </Field>
          </div>
          <Field label="Background">
            <SegmentedControl<BackgroundOpt> label="Background" options={["Nature footage", "Source video, blurred"]} value={bg} onChange={setBg} />
          </Field>
          <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
            <Btn kind="pri" icon="refresh" onClick={go} dis={!!reason || busy}>Regenerate Video</Btn>
            <Btn onClick={() => setOpen(false)}>Cancel</Btn>
            {reason && <span className="hint"><Icon name="info" /><span>{reason}</span></span>}
            {err && <span className="hint err" role="alert"><Icon name="x" /><span>{err}</span></span>}
          </div>
        </div>
      )}
    </div>
  );
});
