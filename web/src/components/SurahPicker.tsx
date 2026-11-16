import { useEffect, useMemo, useState } from "react";
import { matchSurahs } from "../lib/surah";
import type { SurahInfo } from "../lib/types";
import { ArabicName } from "./ArabicName";

interface Props { surahs: SurahInfo[]; value: SurahInfo | null; onPick: (s: SurahInfo | null) => void; id?: string }

/** Searchable surah combobox: by number, transliterated name or the Arabic name in the data. */
export function SurahPicker({ surahs, value, onPick, id }: Props) {
  const [query, setQuery] = useState(value?.name ?? "");
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  useEffect(() => { if (value) setQuery(value.name); }, [value]);
  const matches = useMemo(() => matchSurahs(surahs, query), [surahs, query]);
  const pick = (s: SurahInfo) => { onPick(s); setQuery(s.name); setOpen(false); };
  return (
    <div style={{ position: "relative" }}>
      <input
        id={id} className="in" type="text" role="combobox" aria-expanded={open && matches.length > 0}
        aria-controls="surah-list" aria-autocomplete="list" aria-label="Surah"
        placeholder="Number, name or Arabic name" value={query} spellCheck={false} autoComplete="off"
        onChange={(e) => { setQuery(e.target.value); onPick(null); setOpen(true); setHi(0); }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setHi((h) => Math.min(h + 1, matches.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setHi((h) => Math.max(h - 1, 0)); }
          else if (e.key === "Enter" && open && matches[hi]) { e.preventDefault(); e.stopPropagation(); pick(matches[hi]); }
          else if (e.key === "Escape" && open) { e.stopPropagation(); setOpen(false); }
        }}
      />
      {open && matches.length > 0 && (
        <div className="cmb" id="surah-list" role="listbox" aria-label="Surah matches"
          style={{ position: "absolute", left: 0, right: 0, top: "100%", marginTop: 4, zIndex: 5 }}>
          {matches.map((s, i) => (
            <button key={s.number} type="button" role="option" aria-selected={i === hi} className={i === hi ? "on" : ""}
              onMouseDown={(e) => { e.preventDefault(); pick(s); }}>
              <span className="mono" style={{ width: 24 }}>{s.number}</span>
              <span style={{ fontWeight: 500 }}>{s.name}</span>
              <span className="t2 mono">{s.ayahs} ayahs</span>
              <span style={{ marginLeft: "auto" }}><ArabicName text={s.name_ar} /></span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
