#!/usr/bin/env python3
"""
Rendered-video check: is the right ayah on screen at the right time?

Builds a short low-resolution clip from everyayah.com per-ayah audio (so every
ayah's start is known exactly), renders it with the real ayah_layer compose
graph, then reads the pixels back:

  * for every ayah, fit  frame ≈ bg + Σ c_k · alpha_k  (alpha_k = that ayah's
    own text PNG at its on-screen position). c_k is how visible ayah k is.
    The first frame where c_k ≥ 50% of its peak is when it "appears".
  * appears within [-0.8, +0.5] s of the true start, and the previous ayah is
    gone (c < 10% of its peak) 0.5 s after the true start.
  * ffprobe: audio vs video duration within one frame, constant frame rate,
    uniform video packet timestamps, start_time offsets.
  * runs with the default encoder and with forced x264 and diffs the visible times.

Needs network (first run) + Playwright + ffmpeg:
    python tests/verify_render.py
    pytest -m slow tests/verify_render.py
"""

import json
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

W, H, FPS = 270, 480, 25
SAMPLE_FPS = 10
RECITER = "Alafasy_128kbps"
SURAH, AYAHS = 1, [2, 3, 4, 5]
OUT = os.path.join("tmp", "verify_render")

APPEAR_EARLIEST = -0.8     # s relative to true start (lead 0.35 + fade, with margin)
APPEAR_LATEST = 0.5        # the stated target
GONE_AFTER = 0.5           # previous ayah must be < 10 % this long after the next starts


def build_case():
    """Audio file + timed words with exact (by construction) ayah starts."""
    import bench_sync as bs
    from modules import quran_text

    os.makedirs(OUT, exist_ok=True)
    track = bs.Track(RECITER)
    spans = []
    track.silence(0.6)   # room for the 0.35 s lead; a clip that starts ON the first word cannot lead
    for a in AYAHS:
        t0 = track.t
        track.ayah(SURAH, a)
        spans.append((a, t0, track.t - 0.3))
    audio = os.path.join(OUT, "audio.wav")
    duration = track.save(audio)

    truth = {e[0]: e[1] for e in track.events}
    timed = []
    for a, _, end in spans:
        words = quran_text.ayah_words(SURAH, a)
        start = truth[a]
        step = (end - start) / len(words)
        for i, t in enumerate(words):
            timed.append({"ayah_number": a, "word_index": i, "text": t,
                          "start": round(start + i * step, 3), "end": round(start + (i + 1) * step, 3)})
    return audio, duration, timed, truth


def render(audio, duration, timed, out_path):
    from modules.ayah_layer import (
        build_compose_cmd, build_intervals, make_overlay, render_text_images, resolve_text,
    )
    from modules.renderer import _full_ayah_words

    text = resolve_text(None, "portrait")
    images, pages, title = render_text_images(
        _full_ayah_words(timed, SURAH), "assets/fonts/ScheherazadeNew-Regular.ttf", W, H,
        os.path.join(OUT, "text"), text=text, surah_title=None)
    intervals = build_intervals(timed, pages, duration)
    bg = os.path.join(OUT, "bg.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    f"color=c=0x101418:s={W}x{H}:r={FPS}:d={duration:.3f}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", bg], check=True)
    overlay = make_overlay(W, H, os.path.join(OUT, "overlay.png"), text)
    cmd = build_compose_cmd(bg, overlay, audio, images, intervals, title, out_path,
                            W, H, FPS, duration, text=text)
    subprocess.run(cmd, check=True)
    return images, text


def alpha_canvases(images, text):
    from PIL import Image

    cy = int(text["zone_center"] * H)
    canv = {}
    for (ayah, page), img in images.items():
        a = np.asarray(Image.open(img.path).convert("RGBA"))[..., 3].astype(np.float32) / 255.0
        c = np.zeros((H, W), dtype=np.float32)
        x0, y0 = (W - img.w) // 2, cy - img.h // 2
        ys, xs = max(0, y0), max(0, x0)
        ye, xe = min(H, y0 + img.h), min(W, x0 + img.w)
        c[ys:ye, xs:xe] = a[ys - y0: ye - y0, xs - x0: xe - x0]
        canv[ayah] = canv.get(ayah, 0) + c
    return canv


def visibility(video, canv):
    """{ayah: np.array of coefficients per sampled frame}, sample times."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", video, "-vf", f"fps={SAMPLE_FPS},scale={W}:{H},format=gray",
         "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, H * W).astype(np.float32) / 255.0
    ayahs = sorted(canv)
    A = np.stack([np.ones(H * W, dtype=np.float32)] + [canv[a].ravel() for a in ayahs], axis=1)
    coef = np.linalg.pinv(A) @ frames.T          # (1+K, nframes)
    times = np.arange(frames.shape[0]) / SAMPLE_FPS
    return {a: coef[i + 1] for i, a in enumerate(ayahs)}, times


def appear_times(vis, times):
    out = {}
    for a, c in vis.items():
        peak = c.max()
        out[a] = float(times[int(np.argmax(c >= 0.5 * peak))]) if peak > 0.05 else None
    return out


def check_timing(vis, times, truth):
    problems, drift = [], {}
    ayahs = sorted(truth)
    app = appear_times(vis, times)
    for i, a in enumerate(ayahs):
        if app[a] is None:
            problems.append(f"ayah {a}: never visible")
            continue
        d = app[a] - truth[a]
        drift[a] = round(d, 2)
        if not APPEAR_EARLIEST <= d <= APPEAR_LATEST:
            problems.append(f"ayah {a}: appears {d:+.2f}s from true start (allowed {APPEAR_EARLIEST}..{APPEAR_LATEST})")
        if i > 0:
            prev = ayahs[i - 1]
            k = int(round((truth[a] + GONE_AFTER) * SAMPLE_FPS))
            if k < len(times) and vis[prev][k] >= 0.1 * vis[prev].max():
                problems.append(f"ayah {prev} still on screen {GONE_AFTER}s after ayah {a} starts "
                                f"({vis[prev][k] / vis[prev].max():.0%} of peak)")
    return problems, drift, app


def probe(video, fps):
    def ff(*args):
        return json.loads(subprocess.run(["ffprobe", "-v", "error", "-of", "json", *args, video],
                                         capture_output=True, text=True, check=True).stdout)
    streams = ff("-show_streams")["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    a = next(s for s in streams if s["codec_type"] == "audio")
    pk = ff("-select_streams", "v:0", "-show_entries", "packet=pts_time")["packets"]
    pts = np.sort(np.array([float(p["pts_time"]) for p in pk]))
    deltas = np.diff(pts)
    problems = []
    vd, ad = float(v["duration"]), float(a["duration"])
    if abs(vd - ad) > 1.0 / fps + 1e-3:
        problems.append(f"video {vd:.3f}s vs audio {ad:.3f}s differ by more than one frame")
    if v["r_frame_rate"] != v["avg_frame_rate"]:
        problems.append(f"variable frame rate: r={v['r_frame_rate']} avg={v['avg_frame_rate']}")
    if deltas.size and deltas.max() - deltas.min() > 1e-3:
        problems.append(f"video packet PTS deltas not uniform: {deltas.min():.4f}..{deltas.max():.4f}")
    vs, as_ = float(v.get("start_time", 0)), float(a.get("start_time", 0))
    if abs(vs - as_) > 0.1:
        problems.append(f"start_time offset video {vs:.3f} vs audio {as_:.3f}")
    info = dict(video_s=vd, audio_s=ad, fps=v["avg_frame_rate"], start=(vs, as_),
                video_timebase=v["time_base"], codec=v["codec_name"])
    return problems, info


def run() -> int:
    audio, duration, timed, truth = build_case()
    results, failed = {}, False
    for name, env in (("default", None), ("x264", "x264")):
        if env:
            os.environ["TILAWA_ENCODER"] = env
        else:
            os.environ.pop("TILAWA_ENCODER", None)
        import importlib

        import modules.backgrounds as bg
        bg._HW = None
        importlib.reload(bg)
        import modules.ayah_layer as al
        importlib.reload(al)

        video = os.path.join(OUT, f"out_{name}.mp4")
        images, text = render(audio, duration, timed, video)
        vis, times = visibility(video, alpha_canvases(images, text))
        t_problems, drift, app = check_timing(vis, times, truth)
        p_problems, info = probe(video, FPS)
        problems = t_problems + p_problems
        failed |= bool(problems)
        results[name] = app
        print(f"[{name}] encoder={info['codec']} video={info['video_s']:.3f}s audio={info['audio_s']:.3f}s "
              f"fps={info['fps']} start={info['start']}")
        print(f"[{name}] appear-vs-truth (s): {drift}")
        for p in problems:
            print(f"[{name}] FAIL {p}")
    diffs = {a: round(abs(results['default'][a] - results['x264'][a]), 2)
             for a in truth if results['default'].get(a) is not None and results['x264'].get(a) is not None}
    print(f"default vs x264 appear-time diff (s): {diffs}")
    if any(d > 0.2 for d in diffs.values()):
        print("FAIL encoders disagree by more than 0.2 s")
        failed = True
    print("RESULT:", "FAIL" if failed else "PASS")
    return 1 if failed else 0


def test_verify_render():
    import pytest
    pytest.importorskip("playwright")
    assert run() == 0


test_verify_render = __import__("pytest").mark.slow(test_verify_render)

if __name__ == "__main__":
    sys.exit(run())
