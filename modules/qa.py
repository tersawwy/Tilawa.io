"""
QA report for one run: what was recited, how sure the pipeline is, and whether
the result may be published.

Pure functions over the timed words and the run metadata; no I/O except
write_report(). Blocking gates stop an upload; warnings ask for a human look.
"""

import json
from collections import defaultdict
from typing import Dict, List, Optional

from modules import quran_text

# Gate defaults (overridable via config.yaml `qa:`).
DEFAULTS = {
    "min_confidence": -2.0,        # per-segment mean CTC log-prob (sync falls back below -2.5)
    "tail_fragment_max_words": 2,  # a trailing ayah with this few words recited ...
    "tail_fragment_max_sec": 1.6,  # ... lasting this little is suspicious (held vowel mislabelled)
    "narrow_margin": 0.15,         # detection margin below this is worth a warning
}


def _segments(timed: List[dict]) -> Dict[int, List[dict]]:
    segs = defaultdict(list)
    for w in timed:
        segs[w.get("segment_id", 0)].append(w)
    return segs


def build_strip(timed_words: List[dict]) -> List[dict]:
    """Recitation Strip data: one entry per consecutive run of one ayah in one
    recitation segment: [{ref, start_s, end_s, repeat}]. An ayah that appears
    again later, after something else was recited, is marked as a repeat."""
    runs: List[dict] = []
    for w in timed_words:
        if w["ayah_number"] <= 0:
            continue
        key = (w.get("segment_id"), w["ayah_number"])
        if runs and runs[-1]["_key"] == key:
            runs[-1]["end_s"] = w["end"]
        else:
            runs.append({"_key": key, "ayah": w["ayah_number"], "start_s": w["start"], "end_s": w["end"]})
    seen = set()
    for r in runs:
        r["repeat"] = r["ayah"] in seen
        seen.add(r["ayah"])
    return runs


# Measured on 35 runs (docs/riwaya-measurements.md): no signal in the pipeline separates
# Warsh from Hafs reliably, so the report says what it does NOT check instead of guessing.
SCOPE_NOTE = ("checked against the Hafs 'an 'Asim text only; other readings (e.g. Warsh) are NOT detected, "
              "so a person who knows the recitation should listen before publishing")


def build_report(timed_words: List[dict], meta: dict, audio_duration: Optional[float] = None,
                 qa_cfg: Optional[dict] = None, riwaya: Optional[dict] = None) -> dict:
    cfg = {**DEFAULTS, **(qa_cfg or {})}
    words = [w for w in timed_words if w["ayah_number"] > 0]      # basmala (0) is not numbered
    gates: List[dict] = []                                        # blocking
    warnings: List[dict] = []

    def gate(name, msg, t=None):
        gates.append({"gate": name, "message": msg, "t_s": None if t is None else round(t, 2)})

    def warn(name, msg, t=None, **extra):
        warnings.append({"warning": name, "message": msg, "t_s": None if t is None else round(t, 2), **extra})

    if not words:
        gate("no_words", "No Quran words were aligned to the audio.")

    # ── segments, repeats, confidence ─────────────────────────
    segs = _segments(timed_words)
    seen, repeats = set(), 0
    seg_info = []
    for sid in sorted(segs):
        ws = segs[sid]
        span = {(w["ayah_number"], w["word_index"]) for w in ws}
        is_repeat = bool(span & seen)
        repeats += is_repeat
        seen |= span
        seg_info.append({
            "id": sid, "start": ws[0]["start"], "end": ws[-1]["end"],
            "from": f"{ws[0]['ayah_number']}:{ws[0]['word_index'] + 1}",
            "to": f"{ws[-1]['ayah_number']}:{ws[-1]['word_index'] + 1}",
            "repeat": is_repeat, "confidence": ws[0].get("confidence"),
            "heard_timing": any(w.get("timing") == "heard" for w in ws),
        })
    confs = [s["confidence"] for s in seg_info if s["confidence"] is not None]
    fallback_words = sum(1 for w in timed_words if w.get("timing") == "heard")
    if fallback_words:
        first_fb = next(w["start"] for w in timed_words if w.get("timing") == "heard")
        gate("heard_timing_fallback",
             f"{fallback_words} word(s) use estimated timing (CTC alignment was too weak).", first_fb)
    if confs and min(confs) < cfg["min_confidence"]:
        weakest = min((x for x in seg_info if x["confidence"] is not None), key=lambda x: x["confidence"])
        gate("low_confidence",
             f"Weakest segment confidence {min(confs):.2f} < {cfg['min_confidence']:.2f}.", weakest["start"])

    # ── per-ayah completeness ─────────────────────────────────
    surah = meta.get("surah")
    ayahs = sorted({w["ayah_number"] for w in words})
    per_ayah: Dict[int, dict] = {}
    if surah:
        for a in ayahs:
            heard = len({w["word_index"] for w in words if w["ayah_number"] == a})
            total = len(quran_text.ayah_words(int(surah), a))
            per_ayah[a] = {"heard_words": heard, "ayah_words": total}
        for a in ayahs[1:-1]:                       # edge ayahs may legitimately be cut
            p = per_ayah[a]
            if p["heard_words"] < p["ayah_words"]:
                at = min(w["start"] for w in words if w["ayah_number"] == a)
                warn("partial_ayah", f"Ayah {a}: only {p['heard_words']}/{p['ayah_words']} words heard "
                                     "although it is not at the clip edge.", at, ayah=a)

        # Suspicious tail: the held final sound of one ayah read as the first
        # word(s) of the next. The whole next ayah would be shown on screen.
        if len(ayahs) >= 2:
            last = ayahs[-1]
            lw = [w for w in words if w["ayah_number"] == last]
            dur = lw[-1]["end"] - lw[0]["start"]
            if (len(lw) <= cfg["tail_fragment_max_words"] and len(lw) < per_ayah[last]["ayah_words"]
                    and dur <= cfg["tail_fragment_max_sec"] and lw[0]["word_index"] == 0):
                warn("tail_ayah_fragment",
                     f"Ayah {last} appears only as {len(lw)} word(s) in {dur:.1f}s at the end; it may be "
                     "the held final sound of the previous ayah. The whole ayah would be shown.", lw[0]["start"],
                     ayah=last, previous_ayah=ayahs[-2])

    # ── riwaya (other recitation) ─────────────────────────────
    if riwaya and riwaya.get("suspect"):
        gate("riwaya_suspect", riwaya.get("message", "Recitation may not be Hafs 'an 'Asim."))

    det = meta.get("detection")
    if det and det.get("margin") is not None and det["margin"] < cfg["narrow_margin"]:
        warn("narrow_detection_margin",
             f"Surah detected with a narrow margin ({det['margin']:.2f} over surah {det['runner_up_surah']}).")
    if meta.get("dropped_tail"):
        warn("dropped_tail_words", f"{meta['dropped_tail']} inaudible word(s) dropped at the end.",
             words[-1]["end"] if words else None)

    return {
        "surah": surah,
        "ayahs": ayahs,
        "range": [meta.get("start_ayah"), meta.get("end_ayah")],
        "manual_range": meta.get("manual"),
        "detection": det,
        "audio_seconds": audio_duration,
        "words": len(words),
        "segments": seg_info,
        "repeats": repeats,
        "confidence": {"mean": round(sum(confs) / len(confs), 3) if confs else None,
                       "min": round(min(confs), 3) if confs else None},
        "heard_timing_words": fallback_words,
        "dropped_tail_words": meta.get("dropped_tail", 0),
        "per_ayah": per_ayah,
        "strip": [{"ref": f"{surah}:{r['ayah']}", "start_s": round(r["start_s"], 2),
                   "end_s": round(r["end_s"], 2), "repeat": r["repeat"]} for r in build_strip(timed_words)],
        "text_sha256": meta.get("text_sha256"),
        "scope": SCOPE_NOTE,
        "gates": gates,
        "warnings": warnings,
        "upload_allowed": not gates,
    }


def write_report(report: dict, path: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return path


def format_summary(r: dict) -> str:
    det = r.get("detection")
    how = "manual" if r.get("manual_range") else (
        f"auto, score {det['score']:.2f}, margin {det['margin']:.2f}" if det else "auto")
    span = f"{r['ayahs'][0]}–{r['ayahs'][-1]}" if r["ayahs"] else "none"
    c = r["confidence"]
    lines = [
        "QA report", "---------",
        f"Surah {r['surah']}, ayahs {span} ({how})",
        f"{r['words']} words, {len(r['segments'])} segment(s), {r['repeats']} repeat(s); "
        f"confidence mean {c['mean']} min {c['min']}",
        f"heard-timing words: {r['heard_timing_words']}; dropped tail words: {r['dropped_tail_words']}",
    ]
    lines += [f"BLOCKED  {g['gate']}: {g['message']}" for g in r["gates"]]
    lines += [f"warning  {w['warning']}: {w['message']}" for w in r["warnings"]]
    lines.append("Scope: " + r.get("scope", SCOPE_NOTE))
    lines.append("Upload: " + ("allowed" if r["upload_allowed"] else "REFUSED"))
    return "\n".join(lines)
