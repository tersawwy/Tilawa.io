#!/usr/bin/env python3
"""
Sync benchmark with exact ground truth.

Builds synthetic recitations from everyayah.com per-ayah MP3s (one file = one
ayah, so every ayah's start time is known by construction), including late
starts, full repeats, partial repeats, isti'adha/basmala, long pauses and audio
cut mid-ayah. Runs the real sync module on each and reports how far each
predicted recitation start is from the truth.

Not part of pytest (needs network + models):
    python tests/bench_sync.py              # all cases
    python tests/bench_sync.py B C          # selected cases
"""

import json
import os
import subprocess
import sys
import urllib.request
from statistics import median

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

SR = 16000
CACHE = os.path.join("tmp", "bench_cache")
EVERYAYAH = "https://everyayah.com/data/{reciter}/{name}.mp3"

MEDIAN_TARGET = 0.30
MAX_TARGET = 0.60
# Harder material (mujawwad, degraded audio) gets a looser worst-case bound.
HARD_MEDIAN_TARGET = 0.30
HARD_MAX_TARGET = 1.00


# ─────────────────────────────────────────────────────────────
# Audio building blocks
# ─────────────────────────────────────────────────────────────

def _load(reciter: str, name: str) -> np.ndarray:
    os.makedirs(CACHE, exist_ok=True)
    mp3 = os.path.join(CACHE, f"{reciter.replace('/', '_')}_{name}.mp3")
    if not os.path.exists(mp3):
        urllib.request.urlretrieve(EVERYAYAH.format(reciter=reciter, name=name), mp3)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", mp3, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def _onset(y: np.ndarray) -> float:
    """First moment of speech inside a clip (skip its leading silence)."""
    frame = int(0.01 * SR)
    energy = np.array([np.abs(y[i:i + frame]).mean() for i in range(0, len(y) - frame, frame)])
    thr = max(energy.max() * 0.05, 1e-4)
    idx = int(np.argmax(energy > thr))
    return idx * 0.01


def _rms(y):
    return float(np.sqrt(np.mean(np.square(y)) + 1e-12))


def _mix_at_snr(signal, bed, snr_db):
    bed = bed[: len(signal)]
    gain = _rms(signal) / (_rms(bed) * 10 ** (snr_db / 20))
    return signal + bed * gain


def apply_degradation(y, spec):
    """spec = (kind, value): ("reverb", rt60_s) | ("noise", snr_db) | ("music", snr_db).
    Deterministic (fixed seed) so runs are comparable."""
    kind, value = spec
    rng = np.random.default_rng(1234)
    if kind == "reverb":
        n = int(value * SR)
        t = np.arange(n) / SR
        ir = rng.standard_normal(n) * np.exp(-6.9 * t / value)   # -60 dB at RT60
        ir[0] = 1.0
        from numpy.fft import irfft, rfft
        size = 1 << int(np.ceil(np.log2(len(y) + n)))
        wet = irfft(rfft(y, size) * rfft(ir / np.abs(ir).sum() * 8, size), size)[: len(y)]
        out = 0.4 * y + 0.6 * wet.astype(np.float32)
    elif kind == "noise":            # room ambience: low-passed noise
        white = rng.standard_normal(len(y)).astype(np.float32)
        k = np.ones(24, dtype=np.float32) / 24
        out = _mix_at_snr(y, np.convolve(white, k, mode="same"), value)
    elif kind == "music":            # sustained chord bed with slow swell
        t = np.arange(len(y)) / SR
        bed = sum(np.sin(2 * np.pi * f * t) for f in (220.0, 277.18, 329.63, 440.0))
        bed = bed * (0.6 + 0.4 * np.sin(2 * np.pi * 0.2 * t))
        out = _mix_at_snr(y, bed.astype(np.float32), value)
    else:
        raise ValueError(kind)
    peak = np.abs(out).max()
    return (out / peak * 0.95 if peak > 0.99 else out).astype(np.float32)


class Track:
    """Accumulates audio + ground-truth recitation events (ayah, start)."""

    def __init__(self, reciter: str):
        self.reciter = reciter
        self.parts = []
        self.t = 0.0
        self.events = []  # (ayah, start_seconds, note)

    def silence(self, sec: float):
        self.parts.append(np.zeros(int(sec * SR), dtype=np.float32))
        self.t += sec

    def ayah(self, surah: int, ayah: int, frac_from: float = 0.0, frac_to: float = 1.0,
             note: str = "", label: bool = True):
        y = _load(self.reciter, f"{surah:03d}{ayah:03d}")
        y = y[int(len(y) * frac_from): int(len(y) * frac_to)]
        if label:
            self.events.append((ayah, round(self.t + _onset(y), 3), note))
        self.parts.append(y)
        self.t += len(y) / SR
        self.silence(0.3)

    def raw(self, name: str):
        y = _load(self.reciter, name)
        self.parts.append(y)
        self.t += len(y) / SR
        self.silence(0.3)

    def save(self, path: str, degrade=None):
        audio = np.concatenate(self.parts)
        if degrade:
            audio = apply_degradation(audio, degrade)
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1",
             "-i", "-", path],
            input=audio.tobytes(), check=True,
        )
        return len(audio) / SR


# ─────────────────────────────────────────────────────────────
# Cases
# ─────────────────────────────────────────────────────────────

def case_A(r):  # late start, straight recitation
    t = Track(r); t.silence(3.0)
    for a in range(6, 13):
        t.ayah(75, a)
    return t, 75


def case_B(r):  # full repeat of one ayah
    t = Track(r)
    for a, note in [(6, ""), (7, ""), (7, "repeat"), (8, ""), (9, "")]:
        t.ayah(75, a, note=note)
    return t, 75


def case_C(r):  # partial repeat: last 40% of 67:2 recited again
    t = Track(r)
    t.ayah(67, 1)
    t.ayah(67, 2)
    t.ayah(67, 2, frac_from=0.6, note="partial repeat")
    t.ayah(67, 3)
    return t, 67


def case_D(r):  # isti'adha + basmala + long mid pause
    t = Track(r)
    t.raw("audhubillah")
    t.raw("bismillah")
    t.ayah(112, 1); t.ayah(112, 2)
    t.silence(4.0)
    t.ayah(112, 3); t.ayah(112, 4)
    return t, 112


def case_E(r):  # audio cut mid-ayah
    t = Track(r)
    for a in range(6, 10):
        t.ayah(75, a)
    t.ayah(75, 10, frac_to=0.5, note="cut")
    return t, 75


def case_F(r):  # repeat of two ayahs together, then continue
    t = Track(r)
    for a, note in [(1, ""), (2, ""), (3, ""), (2, "repeat"), (3, "repeat"), (4, "")]:
        t.ayah(97, a, note=note)
    return t, 97


def case_G(r):  # surah 9 opening: no basmala exists
    t = Track(r)
    for a in (1, 2, 3):
        t.ayah(9, a)
    return t, 9


def case_H(r):  # surah 1: the basmala IS ayah 1
    t = Track(r)
    for a in range(1, 8):
        t.ayah(1, a)
    return t, 1


def case_I(r):  # very long ayah (2:282) then the next
    t = Track(r)
    t.ayah(2, 282)
    t.ayah(2, 283)
    return t, 2


def case_J(r):  # sajdah ayah
    t = Track(r)
    for a in (14, 15, 16, 17):
        t.ayah(32, a)
    return t, 32


def case_K(r):  # clip starts mid-ayah
    t = Track(r)
    t.ayah(75, 7, frac_from=0.5, note="starts mid-ayah")
    t.ayah(75, 8)
    t.ayah(75, 9)
    return t, 75


def case_L(r):  # repeat after a pause longer than 10 s
    t = Track(r)
    t.ayah(75, 6); t.ayah(75, 7)
    t.silence(12.0)
    t.ayah(75, 7, note="repeat after long pause")
    t.ayah(75, 8)
    return t, 75


def case_W(r):  # Warsh recitation against the Hafs text (informational)
    t = Track(r)
    for a in (1, 2, 3, 4, 5, 6, 7):
        t.ayah(1, a)
    return t, 1


# name -> spec. degrade: ("reverb", rt60) | ("noise", snr_db) | ("music", snr_db)
# hard=True uses the looser HARD_* targets. info=True reports only (no pass/fail).
def _spec(builder, reciter, degrade=None, hard=False, info=False):
    return dict(builder=builder, reciter=reciter, degrade=degrade, hard=hard or degrade is not None, info=info)


CASES = {
    "A": _spec(case_A, "Alafasy_128kbps"),
    "B": _spec(case_B, "Alafasy_128kbps"),
    "C": _spec(case_C, "Alafasy_128kbps"),
    "D": _spec(case_D, "Alafasy_128kbps"),
    "E": _spec(case_E, "Alafasy_128kbps"),
    "F": _spec(case_F, "Alafasy_128kbps"),
    "A-husary": _spec(case_A, "Husary_128kbps"),
    "B-husary": _spec(case_B, "Husary_128kbps"),
    # edge passages
    "G-tawbah": _spec(case_G, "Alafasy_128kbps"),
    "H-fatiha": _spec(case_H, "Alafasy_128kbps"),
    "I-long": _spec(case_I, "Alafasy_128kbps"),
    "J-sajdah": _spec(case_J, "Alafasy_128kbps"),
    "K-midstart": _spec(case_K, "Alafasy_128kbps"),
    "L-longpause": _spec(case_L, "Alafasy_128kbps"),
    # reciting styles
    "B-basit-mujawwad": _spec(case_B, "Abdul_Basit_Mujawwad_128kbps", hard=True),
    "B-minshawy-mujawwad": _spec(case_B, "Minshawy_Mujawwad_192kbps", hard=True),
    "B-husary-muallim": _spec(case_B, "Husary_Muallim_128kbps"),
    "B-tablaway": _spec(case_B, "Mohammad_al_Tablaway_128kbps"),
    "B-sudais": _spec(case_B, "Abdurrahmaan_As-Sudais_192kbps"),
    # degraded audio
    "B-reverb": _spec(case_B, "Alafasy_128kbps", degrade=("reverb", 1.5)),
    "B-noise10": _spec(case_B, "Alafasy_128kbps", degrade=("noise", 10)),
    "B-music10": _spec(case_B, "Alafasy_128kbps", degrade=("music", 10)),
    "B-music5": _spec(case_B, "Alafasy_128kbps", degrade=("music", 5)),
    # other riwayah (Warsh) against the Hafs text — informational
    "W-warsh-dosary": _spec(case_W, "warsh/warsh_ibrahim_aldosary_128kbps", info=True),
    "W-warsh-yassin": _spec(case_W, "warsh/warsh_yassin_al_jazaery_64kbps", info=True),
}


# ─────────────────────────────────────────────────────────────
# Scoring
# ─────────────────────────────────────────────────────────────

def predicted_events(timed_words):
    """A recitation event starts wherever the segment or the ayah changes."""
    events, prev = [], None
    for w in timed_words:
        if w["ayah_number"] <= 0:  # basmala is subtitled but isn't a numbered ayah
            continue
        key = (w.get("segment_id"), w["ayah_number"])
        if key != prev:
            events.append((w["ayah_number"], w["start"]))
        prev = key
    return events


def match_events(truth, pred):
    """Order-preserving match on ayah label (LCS). Returns pairs + misses."""
    n, m = len(truth), len(pred)
    L = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            L[i][j] = L[i + 1][j + 1] + 1 if truth[i][0] == pred[j][0] else max(L[i + 1][j], L[i][j + 1])
    pairs, i, j = [], 0, 0
    while i < n and j < m:
        if truth[i][0] == pred[j][0]:
            pairs.append((i, j)); i += 1; j += 1
        elif L[i + 1][j] >= L[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs


def run_case(name, config):
    from modules.sync import build_timed_words

    spec = CASES[name]
    builder, reciter = spec["builder"], spec["reciter"]
    track, surah = builder(reciter)
    os.makedirs(CACHE, exist_ok=True)
    audio_path = os.path.join(CACHE, f"case_{name}.mp3")
    dur = track.save(audio_path, degrade=spec["degrade"])
    med_t = HARD_MEDIAN_TARGET if spec["hard"] else MEDIAN_TARGET
    max_t = HARD_MAX_TARGET if spec["hard"] else MAX_TARGET
    config = json.loads(json.dumps(config))
    config["video"]["duration"] = dur

    out = os.path.join(CACHE, f"case_{name}_timed.json")
    try:
        build_timed_words(audio_path=audio_path, config=config, output_path=out)
    except (SystemExit, Exception) as e:  # detection refused / pipeline error
        print(f"\n── Case {name} ({reciter}, surah {surah}, {dur:.1f}s) — PIPELINE STOPPED: {e!r}")
        return {"case": name, "ok": False, "info": spec["info"], "degrade": spec["degrade"],
                "surah_ok": False, "missed": len(track.events), "extra": 0, "splits": 0,
                "median": None, "max": None, "stopped": True}
    with open(out, encoding="utf-8") as f:
        timed = json.load(f)
    with open("tmp/sync_meta.json", encoding="utf-8") as f:
        meta = json.load(f)

    truth = [(a, s) for a, s, _ in track.events]
    pred = predicted_events(timed)
    pairs = match_events(truth, pred)
    errors = [abs(truth[i][1] - pred[j][1]) for i, j in pairs]

    print(f"\n── Case {name} ({reciter}, surah {surah}, {dur:.1f}s) — detected surah {meta['surah']}")
    matched_t = {i for i, _ in pairs}
    matched_p = {j for _, j in pairs}
    for i, (a, s, note) in enumerate(track.events):
        pj = next((j for ti, j in pairs if ti == i), None)
        got = f"{pred[pj][1]:6.2f}s  err {abs(s - pred[pj][1]):.2f}s" if pj is not None else "   MISSED"
        print(f"   ayah {a:>3} @ {s:6.2f}s  →  {got}  {note}")
    leftover = [pred[j] for j in range(len(pred)) if j not in matched_p]
    # A leftover event inside the time span of a true recitation of the same
    # ayah is a segment split / partial restart within that ayah (the displayed
    # ayah does not change): reported, not failed. Anything else is a wrong ayah.
    starts = sorted(s for _, s, _ in track.events)
    extra, splits = [], []
    for a, s in leftover:
        inside = any(ta == a and ts <= s < next((x for x in starts if x > ts), float("inf"))
                     for ta, ts, _ in track.events)
        (splits if inside else extra).append((a, s))
    for a, s in splits:
        print(f"   split  ayah {a:>3} @ {s:6.2f}s  (segment break inside the ayah)")
    for a, s in extra:
        print(f"   EXTRA  ayah {a:>3} @ {s:6.2f}s")

    missed = len(truth) - len(matched_t)
    ok = (
        meta["surah"] == surah and missed == 0 and not extra and errors
        and median(errors) <= med_t and max(errors) <= max_t
    )
    summary = {
        "case": name, "ok": bool(ok), "info": spec["info"], "degrade": spec["degrade"], "surah_ok": meta["surah"] == surah,
        "missed": missed, "extra": len(extra), "splits": len(splits),
        "median": round(median(errors), 3) if errors else None,
        "max": round(max(errors), 3) if errors else None,
    }
    print(f"   → {'INFO' if spec['info'] else 'PASS' if ok else 'FAIL'}  median {summary['median']}s  max {summary['max']}s  "
          f"missed {missed}  extra {len(extra)}")
    return summary


def main():
    import yaml

    with open("config.yaml", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    names = sys.argv[1:] or list(CASES)
    results = [run_case(n, config) for n in names]

    print("\n" + "=" * 64)
    for r in results:
        status = "INFO" if r["info"] else "PASS" if r["ok"] else "FAIL"
        print(f"  {r['case']:<20} {status}{' (stopped)' if r.get('stopped') else ''}  median {r['median']}s  "
              f"max {r['max']}s  missed {r['missed']}  extra {r['extra']}  splits {r.get('splits', 0)}  surah_ok {r['surah_ok']}")
    scored = [r for r in results if not r["info"]]
    print(f"  {sum(r['ok'] for r in scored)}/{len(scored)} passed "
          f"(targets: median ≤ {MEDIAN_TARGET}s, max ≤ {MAX_TARGET}s; hard cases max ≤ {HARD_MAX_TARGET}s)")
    print("=" * 64)


if __name__ == "__main__":
    main()
