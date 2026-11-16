import type { SurahInfo } from "./types";

const strip = (s: string) =>
  s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9؀-ۿ]/g, "");

/** Match by number, transliterated name ("mul", "al-mulk") or the Arabic name in the data. */
export function matchSurahs(all: SurahInfo[], query: string, limit = 6): SurahInfo[] {
  const q = strip(query);
  if (!q) return [];
  if (/^\d+$/.test(q)) {
    const n = Number(q);
    return all.filter((s) => s.number === n || String(s.number).startsWith(q)).slice(0, limit);
  }
  const noAl = q.replace(/^al/, "");
  return all
    .filter((s) => {
      const n = strip(s.name);
      return n.includes(q) || strip(s.name.replace(/^(Al|An|Ar|As|Ash|At|Az|Ad)-/i, "")).startsWith(noAl) || strip(s.name_ar).includes(q);
    })
    .slice(0, limit);
}

export interface RangeCheck { endError?: string; startError?: string; ok: boolean }

/** "Al-Mulk has 30 ayahs. Choose an end ayah from 1 to 30." as the person types. */
export function checkRange(s: SurahInfo | null, start: string, end: string): RangeCheck {
  if (!s) return { ok: false };
  const a = /^\d+$/.test(start) ? Number(start) : NaN;
  const b = /^\d+$/.test(end) ? Number(end) : NaN;
  const r: RangeCheck = { ok: true };
  if (start === "" || Number.isNaN(a)) { r.startError = "Enter the first ayah as a number."; r.ok = false; }
  else if (a < 1 || a > s.ayahs) { r.startError = `${s.name} has ${s.ayahs} ayahs. Choose a start ayah from 1 to ${s.ayahs}.`; r.ok = false; }
  if (end === "" || Number.isNaN(b)) { r.endError = "Enter the last ayah as a number."; r.ok = false; }
  else if (b < 1 || b > s.ayahs) { r.endError = `${s.name} has ${s.ayahs} ayahs. Choose an end ayah from 1 to ${s.ayahs}.`; r.ok = false; }
  else if (!r.startError && b < a) { r.endError = `The end ayah can't come before the start ayah (${a}).`; r.ok = false; }
  return r;
}
