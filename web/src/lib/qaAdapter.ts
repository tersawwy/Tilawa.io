/**
 * The ONLY place that knows the field names of the pipeline's `.qa.json`
 * (written by modules/qa.py) and turns them into what the Review screen shows.
 * All user-facing wording for checks lives here, so a change in the pipeline's
 * report touches one file.
 */
import type { SurahInfo } from "./types";

// ── The real .qa.json (modules/qa.py build_report) ─────────────────────
export interface QaIssueRaw { gate?: string; warning?: string; message: string; t_s: number | null; ayah?: number; previous_ayah?: number }
export interface QaJson {
  surah: number | null;
  ayahs: number[];
  range: [number | null, number | null];
  manual_range: boolean | null;
  detection: { score: number; runner_up_surah: number | null; runner_up_score: number; margin: number } | null;
  audio_seconds: number | null;
  words: number;
  strip: { ref: string; start_s: number; end_s: number; repeat: boolean }[];
  heard_timing_words: number;
  dropped_tail_words: number;
  text_sha256: string | null;
  gates: QaIssueRaw[];
  warnings: QaIssueRaw[];
  upload_allowed: boolean;
}
export interface Integrity { ok: boolean; reason: string | null }

// ── What the UI shows ──────────────────────────────────────────────────
export type ActionKind = "moment" | "override" | "start";
export interface Issue {
  level: "blocking" | "warning";
  code: string;
  title: string;
  text: string;
  t: number | null;
  when: string;                 // "at 0:24" | "whole clip" | ""
  action: { label: string; kind: ActionKind } | null;
}
export interface StripSeg { ref: string; start: number; end: number; dur: number; repeat: boolean }
export interface Tick { t: number; kind: "w" | "b"; label: string; issue: number }   // issue = index in [...blocking, ...warnings]
export interface Candidate { surah: number; name: string; score: number }
export interface ReviewModel {
  verdict: { kind: "ready" | "warn" | "block"; text: string };
  surah: { number: number; name: string; name_ar: string | null } | null;
  rangeText: string;
  manual: boolean;
  confidence: number | null;
  margin: number | null;
  candidates: Candidate[] | null;     // shown when the surah match is close
  integrity: Integrity;
  blocking: Issue[];
  warnings: Issue[];
  strip: StripSeg[];
  ticks: Tick[];
  uploadBlockedReason: string | null;
  audioSeconds: number | null;
}

const clock = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function warningIssue(w: QaIssueRaw, surah: number | null): Issue {
  const s = surah ?? "";
  const base = { level: "warning" as const, t: w.t_s, when: w.t_s != null ? `at ${clock(w.t_s)}` : "whole clip" };
  const moment = { label: "Play This Moment", kind: "moment" as const };
  switch (w.warning) {
    case "partial_ayah":
      return { ...base, code: "partial_ayah", title: "Partial ayah", action: moment,
        text: `${s}:${w.ayah} is missing some words in the recitation, so the audio may not cover the whole ayah shown.` };
    case "tail_ayah_fragment":
      return { ...base, code: "tail_ayah_fragment", title: "Fragment at the end", action: moment,
        text: `A held final sound of ${s}:${w.previous_ayah ?? (w.ayah ? w.ayah - 1 : "")} may have been read as the first word of ${s}:${w.ayah}, so a short piece of ${s}:${w.ayah} sits at the end.` };
    case "narrow_detection_margin":
      return { ...base, code: "narrow_detection_margin", title: "Surah match is close", when: "whole clip",
        action: { label: "Play From Start", kind: "moment" }, text: "Two surahs matched almost equally well. Check the surah before posting." };
    case "dropped_tail_words":
      return { ...base, code: "dropped_tail_words", title: "Words dropped at the end", action: moment,
        text: "A few sounds at the very end couldn’t be heard clearly and were left out." };
    default:
      return { ...base, code: w.warning ?? "warning", title: "Check this part", action: moment, text: w.message };
  }
}

function gateIssue(g: QaIssueRaw): Issue {
  const base = { level: "blocking" as const, t: g.t_s, when: g.t_s != null ? `near ${clock(g.t_s)}` : "" };
  const setSurah = { label: "Set the Surah and Ayahs", kind: "override" as const };
  switch (g.gate) {
    case "no_words":
      return { ...base, code: "no_words", title: "No words matched", action: setSurah,
        text: "Tilawa couldn’t match any of the recitation to the Quran text." };
    case "heard_timing_fallback":
      return { ...base, code: "heard_timing_fallback", title: "Words don’t line up with the audio", action: setSurah,
        text: `Only part of the recitation matched the text, so words may appear at the wrong time.${g.t_s != null ? ` The weakest part is near ${clock(g.t_s)}.` : ""}` };
    case "low_confidence":
      return { ...base, code: "low_confidence", title: "Words may not line up with the audio", action: setSurah,
        text: `Some of the recitation matched the text poorly, so words may appear at the wrong time.${g.t_s != null ? ` The weakest part is near ${clock(g.t_s)}.` : ""}` };
    case "riwaya_suspect":
      return { ...base, code: "riwaya_suspect", title: "This may be a different recitation style", action: null,
        text: "Tilawa checks text in the Hafs reading. This recording may use another reading, so the words could differ." };
    default:
      return { ...base, code: g.gate ?? "blocking", title: "A problem needs fixing", action: setSurah, text: g.message };
  }
}

export function adapt(qa: QaJson, integrity: Integrity, surahs: SurahInfo[]): ReviewModel {
  const info = qa.surah ? surahs.find((s) => s.number === qa.surah) ?? null : null;
  // "estimated timing" and "low confidence" have one cause and one fix: show it once
  const gates = qa.gates.some((g) => g.gate === "heard_timing_fallback") ? qa.gates.filter((g) => g.gate !== "low_confidence") : qa.gates;
  const blocking = gates.map(gateIssue);
  if (!integrity.ok) {
    blocking.push({
      level: "blocking", code: "text_integrity", title: "Quran text could not be verified", t: null, when: "",
      text: `${integrity.reason ?? "The text check failed."} Don’t post this video until the text is restored.`,
      action: null,
    });
  }
  const warnings = qa.warnings.map((w) => warningIssue(w, qa.surah));

  const verdict: ReviewModel["verdict"] = blocking.length
    ? { kind: "block", text: `Blocked: ${plural(blocking.length, "problem", "problems")} must be fixed before upload` }
    : warnings.length
      ? { kind: "warn", text: `Ready, ${plural(warnings.length, "warning", "warnings")} to check` }
      : { kind: "ready", text: "Ready to post" };

  const strip: StripSeg[] = qa.strip.map((s) => ({ ref: s.ref, start: s.start_s, end: s.end_s, dur: Math.max(s.end_s - s.start_s, 0.1), repeat: s.repeat }));
  const all = [...blocking, ...warnings];
  const ticks: Tick[] = all.flatMap((i, idx) => (i.t != null && i.code !== "narrow_detection_margin"
    ? [{ t: i.t, kind: (i.level === "blocking" ? "b" : "w") as "b" | "w", label: i.title, issue: idx }] : []));

  const close = qa.warnings.some((w) => w.warning === "narrow_detection_margin") && qa.detection;
  const nameOf = (n: number) => surahs.find((s) => s.number === n)?.name ?? `Surah ${n}`;
  const candidates = close && qa.surah && qa.detection?.runner_up_surah
    ? [{ surah: qa.surah, name: nameOf(qa.surah), score: qa.detection.score },
       { surah: qa.detection.runner_up_surah, name: nameOf(qa.detection.runner_up_surah), score: qa.detection.runner_up_score }]
    : null;

  const [a, b] = [qa.ayahs[0], qa.ayahs[qa.ayahs.length - 1]];
  return {
    verdict,
    surah: qa.surah ? { number: qa.surah, name: info?.name ?? `Surah ${qa.surah}`, name_ar: info?.name_ar ?? null } : null,
    rangeText: a == null ? "" : a === b ? `ayah ${a}` : `ayahs ${a}–${b}`,
    manual: !!qa.manual_range,
    confidence: qa.detection?.score ?? null,
    margin: qa.detection?.margin ?? null,
    candidates, integrity, blocking, warnings, strip, ticks,
    uploadBlockedReason: blocking.length ? "Fix the blocking problem to upload" : null,
    audioSeconds: qa.audio_seconds,
  };
}
