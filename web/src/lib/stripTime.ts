import type { StripSeg } from "./qaAdapter";

/** The strip draws ayahs side by side with widths proportional to their length; the
 *  silence between them isn't drawn. These map between video time and strip position. */
export function totalDur(strip: StripSeg[]): number {
  return strip.reduce((a, s) => a + s.dur, 0);
}

/** Video time → 0..1 along the strip (snaps into the nearest segment when in a gap). */
export function timeToFrac(strip: StripSeg[], t: number): number {
  const tot = totalDur(strip);
  if (!strip.length || tot === 0) return 0;
  let cum = 0;
  for (const s of strip) {
    if (t < s.start) return cum / tot;               // in the gap before this segment
    if (t <= s.end) return (cum + Math.min(t - s.start, s.dur)) / tot;
    cum += s.dur;
  }
  return 1;
}

/** Seeking to a segment lands this far before its first word, so the text can fade in. */
export const SEEK_LEAD = 0.3;

/** Index of the segment playing at t (the nearest earlier one during a pause). A time just
 *  before a segment's start counts as that segment: that is where seeking puts the playhead. */
export function segmentAt(strip: StripSeg[], t: number): number {
  let idx = 0;
  strip.forEach((s, i) => { if (t >= s.start - SEEK_LEAD - 0.05) idx = i; });
  return idx;
}
