import { fmt } from "../lib/format";
import type { StripSeg, Tick } from "../lib/qaAdapter";
import { segmentAt, timeToFrac, totalDur } from "../lib/stripTime";
import { Icon } from "./Icon";

interface Props {
  strip: StripSeg[];
  ticks: Tick[];
  time: number;
  highlight: number | null;                         // issue index hovered elsewhere
  onHover: (issue: number | null) => void;
  onSeekSegment: (i: number) => void;
  onSeekTick: (t: Tick) => void;
}

/** The signature element: one segment per ayah, widths proportional to duration, repeats
 *  stacked, amber and red ticks for checks, a playhead that follows the video. */
export function RecitationStrip({ strip, ticks, time, highlight, onHover, onSeekSegment, onSeekTick }: Props) {
  const tot = totalDur(strip);
  const act = segmentAt(strip, time);
  return (
    <section style={{ display: "flex", flexDirection: "column", gap: 12 }} aria-label="Recitation Strip">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 16, flexWrap: "wrap" }}>
        <h2 className="h2 sm">Recitation Strip</h2>
        <div className="legend">
          <span><Icon name="warn" cls="ic12" /><span style={{ color: "var(--amb)" }}>Warning</span></span>
          <span><Icon name="ban" cls="ic12" /><span style={{ color: "var(--red)" }}>Blocking</span></span>
          <span><Icon name="repeat" cls="ic12" />Repeated ayah</span>
          <span className="mono">← →</span><span style={{ marginLeft: -10 }}>Previous or next ayah</span>
        </div>
      </div>
      <div className="strip">
        <div className="tk">
          {ticks.map((t) => (
            <button key={`${t.issue}-${t.t}`} type="button" className={`tick ${t.kind}${highlight === t.issue ? " hl" : ""}`}
              style={{ left: `${timeToFrac(strip, t.t) * 100}%` }}
              aria-label={`${t.label} at ${fmt(t.t)}`} title={`${t.label} at ${fmt(t.t)}`}
              onClick={() => onSeekTick(t)}
              onMouseEnter={() => onHover(t.issue)} onMouseLeave={() => onHover(null)} onFocus={() => onHover(t.issue)} onBlur={() => onHover(null)}>
              <Icon name={t.kind === "w" ? "warn" : "ban"} cls="ic12" /><span className="ln" />
            </button>
          ))}
        </div>
        <div className="segs">
          {strip.map((s, i) => {
            const narrow = s.dur / tot < 0.05;
            return (
              <button key={i} type="button" style={{ flex: `${s.dur} 1 0` }}
                className={`sgm${s.repeat ? " rep" : ""}${act === i ? " act" : ""}${narrow ? " nar" : ""}`}
                aria-label={`${s.ref}, ${s.dur.toFixed(1)} seconds${s.repeat ? ", repeated" : ""}`}
                aria-current={act === i ? "true" : undefined}
                onClick={() => onSeekSegment(i)}>
                <span>{s.ref}</span>
                {s.repeat && !narrow && <Icon name="repeat" cls="ic12" />}
              </button>
            );
          })}
          <div className="ph" style={{ left: `${timeToFrac(strip, time) * 100}%` }} aria-hidden="true" />
        </div>
        <div className="ax" aria-hidden="true">
          {[0, 0.25, 0.5, 0.75, 1].map((m) => <span key={m}>{fmt(tot * m)}</span>)}
        </div>
      </div>
    </section>
  );
}
