import { Icon } from "./Icon";

interface Props {
  time?: string;
  total?: string;
  pct?: number;
  tag?: string;
  pop?: boolean;
  skeleton?: boolean;
  empty?: string;
  landscape?: boolean;
  ink?: string;        // text colour of the chosen text theme (tints the placeholder text)
  accent?: string;     // accent colour (ayah marker, title)
}

/** Placeholder player frame (9:16). Ayah text is never invented: until a real
 *  video is available the text area is a grey bar labelled "Ayah text from source". */
export function Player({ time = "0:00", total = "0:58", pct = 0, tag = "", pop, skeleton, empty, landscape, ink, accent }: Props) {
  if (empty) {
    return (
      <div className="plr nov">
        <span style={{ color: "var(--t2)" }}><Icon name="film" cls="ic20" /></span>
        <span className="s13">{empty}</span>
      </div>
    );
  }
  if (skeleton) {
    return (
      <div className="plr sk" role="img" aria-label="Video loading">
        <div className="plr-mid"><div className="ayph"><i /><i style={{ width: "70%" }} /></div></div>
        <div className="plr-bar">
          <span className="sk-b" style={{ width: 28, height: 28, borderRadius: 8 }} />
          <span className="sk-b" style={{ width: 64, height: 10, borderRadius: 3 }} />
          <div className="scr" style={{ background: "var(--b)" }} />
        </div>
      </div>
    );
  }
  return (
    <div className={`plr${landscape ? " land" : ""}`}>
      {tag && <span className="plr-tag mono">{tag}</span>}
      <div className="plr-mid">
        <div className={`ayph${pop ? " pop" : ""}`} lang="ar" dir="rtl">
          <i style={ink ? { background: ink, opacity: 0.85 } : undefined} />
          <i style={{ width: "78%", ...(ink ? { background: ink, opacity: 0.85 } : {}) }} />
          <i style={{ width: "52%", ...(accent ? { background: accent } : {}) }} />
        </div>
        <div className="cap">Ayah text from source</div>
      </div>
      <div className="plr-bar">
        <button className="pb" type="button" aria-label="Play" title="Play (Space)"><Icon name="play" /></button>
        <span className="mono">{time} / {total}</span>
        <div className="scr"><i style={{ width: `${pct}%` }} /></div>
      </div>
    </div>
  );
}
