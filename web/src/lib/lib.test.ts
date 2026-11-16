import { describe, expect, it } from "vitest";
import { adapt, type QaJson } from "./qaAdapter";
import { reduce } from "./runState";
import { segmentAt, timeToFrac } from "./stripTime";
import { checkRange, matchSurahs } from "./surah";
import { looksLikeYouTube } from "./youtube";
import { parseClock, toClock } from "./format";
import type { SurahInfo } from "./types";

const SURAHS: SurahInfo[] = [
  { number: 32, name: "As-Sajdah", name_ar: "السجدة", ayahs: 30 },
  { number: 67, name: "Al-Mulk", name_ar: "الملك", ayahs: 30 },
  { number: 68, name: "Al-Qalam", name_ar: "القلم", ayahs: 52 },
  { number: 112, name: "Al-Ikhlas", name_ar: "الإخلاص", ayahs: 4 },
];
const OK = { ok: true, reason: null };
const qa = (over: Partial<QaJson> = {}): QaJson => ({
  surah: 67, ayahs: [1, 2, 3], range: [1, 3], manual_range: false,
  detection: { score: 0.91, runner_up_surah: 68, runner_up_score: 0.3, margin: 0.61 },
  audio_seconds: 30, words: 40,
  strip: [{ ref: "67:1", start_s: 0.5, end_s: 10, repeat: false }, { ref: "67:2", start_s: 11, end_s: 21, repeat: false },
          { ref: "67:2", start_s: 25, end_s: 30, repeat: true }],
  heard_timing_words: 0, dropped_tail_words: 0, text_sha256: "x", gates: [], warnings: [], upload_allowed: true, ...over,
});

describe("qaAdapter", () => {
  it("clean run: Ready to post, no tick, 'No problems' state", () => {
    const m = adapt(qa(), OK, SURAHS);
    expect(m.verdict).toEqual({ kind: "ready", text: "Ready to post" });
    expect(m.blocking).toHaveLength(0); expect(m.warnings).toHaveLength(0); expect(m.ticks).toHaveLength(0);
    expect(m.surah?.name_ar).toBe("الملك");                       // Arabic comes from the data, not the adapter
    expect(m.rangeText).toBe("ayahs 1–3");
  });
  it("warnings: counted in the verdict, timestamped, with a Play This Moment action", () => {
    const m = adapt(qa({ warnings: [
      { warning: "partial_ayah", message: "x", t_s: 24.3, ayah: 2 },
      { warning: "tail_ayah_fragment", message: "y", t_s: 56.4, ayah: 3, previous_ayah: 2 }] }), OK, SURAHS);
    expect(m.verdict.text).toBe("Ready, 2 warnings to check");
    expect(m.warnings[0].when).toBe("at 0:24");
    expect(m.warnings[1].text).toContain("67:2");
    expect(m.warnings[1].action?.label).toBe("Play This Moment");
    expect(m.ticks.map((t) => [t.t, t.kind])).toEqual([[24.3, "w"], [56.4, "w"]]);
    expect(m.uploadBlockedReason).toBeNull();
  });
  it("blocking gate: red verdict, fix action, blocks upload", () => {
    const m = adapt(qa({ gates: [{ gate: "heard_timing_fallback", message: "m", t_s: 28.5 }], upload_allowed: false }), OK, SURAHS);
    expect(m.verdict.text).toBe("Blocked: 1 problem must be fixed before upload");
    expect(m.blocking[0].action?.label).toBe("Set the Surah and Ayahs");
    expect(m.blocking[0].text).toContain("0:28");
    expect(m.ticks[0].kind).toBe("b");
    expect(m.uploadBlockedReason).toBe("Fix the blocking problem to upload");
  });
  it("estimated timing and low confidence are shown as one problem", () => {
    const m = adapt(qa({ gates: [{ gate: "heard_timing_fallback", message: "a", t_s: 0.02 }, { gate: "low_confidence", message: "b", t_s: 0.02 }], upload_allowed: false }), OK, SURAHS);
    expect(m.blocking.map((i) => i.code)).toEqual(["heard_timing_fallback"]);
    expect(m.verdict.text).toBe("Blocked: 1 problem must be fixed before upload");
    expect(adapt(qa({ gates: [{ gate: "low_confidence", message: "b", t_s: 3 }], upload_allowed: false }), OK, SURAHS).blocking).toHaveLength(1);
  });
  it("a failed text-integrity check is its own blocking problem", () => {
    const m = adapt(qa(), { ok: false, reason: "The bundled Quran text no longer matches its checksum." }, SURAHS);
    expect(m.verdict.kind).toBe("block");
    expect(m.blocking.map((i) => i.code)).toEqual(["text_integrity"]);
    expect(m.integrity.ok).toBe(false); expect(m.uploadBlockedReason).not.toBeNull();
  });
  it("close surah match shows the two candidates with their scores", () => {
    const m = adapt(qa({ detection: { score: 0.62, runner_up_surah: 68, runner_up_score: 0.57, margin: 0.05 },
      warnings: [{ warning: "narrow_detection_margin", message: "n", t_s: null }] }), OK, SURAHS);
    expect(m.candidates?.map((c) => [c.name, c.score])).toEqual([["Al-Mulk", 0.62], ["Al-Qalam", 0.57]]);
    expect(m.warnings[0].when).toBe("whole clip"); expect(m.ticks).toHaveLength(0);
  });
  it("singular wording and manual range", () => {
    expect(adapt(qa({ warnings: [{ warning: "dropped_tail_words", message: "d", t_s: 29 }] }), OK, SURAHS).verdict.text).toBe("Ready, 1 warning to check");
    expect(adapt(qa({ manual_range: true, detection: null }), OK, SURAHS).manual).toBe(true);
  });
});

describe("stripTime", () => {
  const strip = adapt(qa(), OK, SURAHS).strip;           // durations 9.5, 10, 5 → total 24.5
  it("maps video time to a position along the strip, skipping silence", () => {
    expect(timeToFrac(strip, 0)).toBe(0);
    expect(timeToFrac(strip, 10.5)).toBeCloseTo(9.5 / 24.5);      // in the gap → end of segment 1
    expect(timeToFrac(strip, 11)).toBeCloseTo(9.5 / 24.5);
    expect(timeToFrac(strip, 16)).toBeCloseTo(14.5 / 24.5);
    expect(timeToFrac(strip, 99)).toBe(1);
  });
  it("finds the segment playing now", () => {
    expect([0.6, 10.5, 12, 26].map((t) => segmentAt(strip, t))).toEqual([0, 0, 1, 2]);
  });
  it("a seek lands just before a segment and still counts as that segment", () => {
    expect(segmentAt(strip, 11 - 0.3)).toBe(1);         // ArrowRight from segment 0 must show segment 1
    expect(segmentAt(strip, 25 - 0.3)).toBe(2);
    expect(segmentAt(strip, 11 - 1)).toBe(0);           // a real pause stays with the previous one
  });
});

describe("runState.reduce", () => {
  it("folds events into stage state and is replay-safe", () => {
    const ev = [
      { type: "queued", ahead: 1, t: 0 }, { type: "started", t: 0 },
      { type: "stage", id: "source", state: "start", t: 0.1 }, { type: "stage", id: "source", state: "done", t: 2 },
      { type: "stage", id: "sync", state: "start", t: 2 }, { type: "progress", stage: "sync", pct: 55, detail: "Matching words to the Quran", overall: 0.27, t: 10 },
    ];
    const r = reduce(ev);
    expect(r.queuedAhead).toBeNull(); expect(r.started).toBe(true);
    expect(r.stages.source.state).toBe("done"); expect(r.stages.sync).toMatchObject({ state: "run", pct: 55 });
    expect(r.stages.render.state).toBe("wait"); expect(r.overall).toBe(0.27);
    expect(reduce(ev)).toEqual(r);
  });
  it("captures done and error", () => {
    expect(reduce([{ type: "error", code: "disk_full", free_bytes: 6e8 }]).error?.code).toBe("disk_full");
    expect(reduce([{ type: "done", id: "Al-Mulk_67_1-5", size_bytes: 1, duration_s: 58 }]).done?.id).toBe("Al-Mulk_67_1-5");
  });
});

describe("surah matching and validation", () => {
  it("matches by number, name fragment and Arabic name from the data", () => {
    expect(matchSurahs(SURAHS, "mul")[0].number).toBe(67);
    expect(matchSurahs(SURAHS, "67")[0].name).toBe("Al-Mulk");
    expect(matchSurahs(SURAHS, "القلم")[0].number).toBe(68);
    expect(matchSurahs(SURAHS, "zzz")).toEqual([]);
  });
  it("says what's wrong, as the person types", () => {
    expect(checkRange(SURAHS[1], "1", "31").endError).toBe("Al-Mulk has 30 ayahs. Choose an end ayah from 1 to 30.");
    expect(checkRange(SURAHS[1], "5", "3").endError).toContain("can't come before");
    expect(checkRange(SURAHS[1], "1", "30").ok).toBe(true);
    expect(checkRange(null, "1", "5").ok).toBe(false);
  });
});

describe("inputs", () => {
  it("YouTube links", () => {
    for (const u of ["youtube.com/watch?v=abc", "https://youtu.be/abc", "https://www.youtube.com/shorts/abc"]) expect(looksLikeYouTube(u)).toBe(true);
    for (const u of ["https://example.com/watch?v=abc", "youtube.com", "not a link"]) expect(looksLikeYouTube(u)).toBe(false);
  });
  it("clock fields", () => {
    expect(parseClock("01:10")).toBe(70); expect(parseClock("1:02:03")).toBe(3723); expect(parseClock("1:70")).toBeNull();
    expect(toClock(70)).toBe("01:10"); expect(toClock(3723)).toBe("1:02:03");
  });
});
