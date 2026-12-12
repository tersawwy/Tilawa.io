#!/usr/bin/env python3
"""
QuranAI — TikTok Pipeline
Usage (fully automatic — surah/ayah detected from the audio):
    python main.py --url "https://youtube.com/watch?v=..." --duration 45

Optional overrides:
    python main.py --url "..." --duration 45 \
                   --surah 1 --start-ayah 1 --end-ayah 7 \
                   --start-time "00:00:10"
"""

import argparse
import os
import subprocess
import sys

import yaml

from modules.events import emit


def load_config(path: str = "config.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_dotenv(path: str = ".env"):
    """Load KEY=value lines from .env into the environment (existing
    environment variables win). Placeholder values from .env.example are
    ignored."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip().strip('"').strip("'")
            if value and not value.startswith("your_"):
                os.environ.setdefault(key, value)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Tilawa — turn a Quran recitation on YouTube into a subtitled video (posting to TikTok is optional and off by default)"
    )
    parser.add_argument("--url", required=True, help="YouTube video URL")
    parser.add_argument("--surah", type=int, default=None, help="(Optional) Override: Surah number (1-114)")
    parser.add_argument("--start-ayah", type=int, default=None, help="(Optional) Override: First ayah")
    parser.add_argument("--end-ayah", type=int, default=None, help="(Optional) Override: Last ayah")
    parser.add_argument(
        "--start-time",
        default="00:00:00",
        help="Start offset in YouTube video (HH:MM:SS), default 00:00:00",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Seconds of audio to clip from the video. Overrides video.duration in config.yaml.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print the full stack trace when something fails.",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="EXPERIMENTAL: post the video to TikTok through browser automation, which may break "
             "TikTok's Terms of Service. Off by default; posts as private unless tiktok.privacy says otherwise.",
    )
    parser.add_argument(
        "--no-upload",
        action="store_true",
        help="Render only (the default). Kept for older scripts; wins over --upload.",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml (default: config.yaml)",
    )
    parser.add_argument(
        "--output",
        default="output/final_video.mp4",
        help="Output video path (default: output/final_video.mp4)",
    )
    parser.add_argument(
        "--style",
        choices=["mushaf", "word-pop"],
        default=None,
        help="Render style: 'mushaf' (full ayah, default) or 'word-pop' (one word at a time). "
             "Overrides render.style in config.yaml.",
    )
    parser.add_argument(
        "--background",
        choices=["video", "ambient"],
        default=None,
        help="Mushaf background: 'video' (the YouTube video itself, softly blurred) or "
             "'ambient' (calm moving scene: Pixabay or Pexels footage if a key is set, else generated). "
             "Overrides render.background in config.yaml.",
    )
    parser.add_argument(
        "--aspect",
        choices=["portrait", "landscape"],
        default=None,
        help="Output aspect ratio: 'portrait' (9:16, 1080×1920) or 'landscape' (16:9, 1920×1080). "
             "Overrides output.aspect in config.yaml.",
    )
    parser.add_argument(
        "--mood",
        default=None,
        help="Nature footage mood for --background ambient (Pixabay/Pexels key or own clips): "
             "'auto' or any mood in sourcing.moods of config.yaml (rain, mountains, sky, ocean, forest, "
             "desert, waterfall, snow, stars, garden, sunrise). 'auto' picks one per surah. "
             "Overrides sourcing.mood in config.yaml.",
    )
    parser.add_argument(
        "--moody",
        action="store_true",
        help="word-pop: darker, cooler, slightly desaturated footage (brightness 0.42, navy dim, 25%% less colour).",
    )
    parser.add_argument(
        "--no-text-panel",
        action="store_true",
        help="word-pop: no dark box behind the words (bare text). Overrides render.word_pop.panel.",
    )
    parser.add_argument(
        "--text-theme",
        default=None,
        help="Ayah text look: classic (default), ivory, gold, nightblue, softcontrast, or one you add under "
             "render.text_themes in config.yaml. Overrides render.text_theme.",
    )
    args = parser.parse_args()
    from modules import quran_text
    try:
        quran_text.validate_range(args.surah, args.start_ayah, args.end_ayah)
    except ValueError as e:
        parser.error(str(e))
    return args


def ensure_dirs():
    for d in ["tmp", "output", "cookies"]:
        os.makedirs(d, exist_ok=True)


_LOCK_FD = None


def acquire_run_lock():
    """All runs share tmp/ (and clean it on start and end), so two at once
    delete each other's audio and clips. Refuse to start while another runs.
    The lock is released by the OS when this process exits, even on a crash."""
    global _LOCK_FD
    import fcntl

    _LOCK_FD = open(os.path.join("tmp", ".run.lock"), "w")
    try:
        fcntl.flock(_LOCK_FD, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("main.py: another Tilawa run is already using tmp/. "
                 "Wait for it to finish (or stop it) and try again.")


def clean_tmp():
    """Remove per-run artifacts from tmp/ so a new video never reuses stale
    audio, timings, or scene data. quran_clean.json is a durable Quran-text
    cache (not per-run) and is kept."""
    import shutil

    keep = {"quran_clean.json", ".run.lock"}
    for name in os.listdir("tmp"):
        if name in keep:
            continue
        path = os.path.join("tmp", name)
        if os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.remove(path)


def run():
    args = parse_args()
    load_dotenv()
    config = load_config(args.config)
    ensure_dirs()
    acquire_run_lock()
    clean_tmp()

    # CLI flags override config.yaml settings
    style  = args.style  or config.get("render", {}).get("style", "mushaf")
    aspect = args.aspect or config.get("output", {}).get("aspect", "portrait")
    background = args.background or config.get("render", {}).get("background", "ambient")
    if args.duration:
        config["video"]["duration"] = args.duration
    if args.mood:
        moods = list((config.get("sourcing", {}).get("moods") or {}).keys())
        if args.mood != "auto" and args.mood not in moods:
            sys.exit(f"main.py: error: unknown --mood '{args.mood}'. Choose auto or one of: {', '.join(sorted(moods))}.")
        config.setdefault("sourcing", {})["mood"] = args.mood
    if args.text_theme:
        from modules.ayah_layer import available_text_themes

        themes = available_text_themes(config.get("render"))
        if args.text_theme not in themes:
            sys.exit(f"main.py: error: unknown --text-theme '{args.text_theme}'. Choose one of: {', '.join(themes)}.")
        config.setdefault("render", {})["text_theme"] = args.text_theme

    if args.moody:
        bg = config.setdefault("background", {})
        bg.update({"brightness": 0.42, "dim_color": [6, 10, 22], "desaturate": 0.25})
    if args.no_text_panel:
        config.setdefault("render", {}).setdefault("word_pop", {})["panel"] = False

    # Inject resolved values back into config so downstream modules see them
    config.setdefault("render",  {})["style"]  = style
    config.setdefault("output",  {})["aspect"] = aspect

    dims = "1080×1920 (portrait)" if aspect == "portrait" else "1920×1080 (landscape)"

    print("\n" + "=" * 60)
    print("  QuranAI Pipeline Starting")
    print("=" * 60)
    print(f"  YouTube URL  : {args.url}")
    print(f"  Surah        : {args.surah}")
    print(f"  Ayahs        : {args.start_ayah} → {args.end_ayah}")
    print(f"  Start time   : {args.start_time}")
    print(f"  Duration     : {config['video']['duration']}s")
    print(f"  Style        : {style}")
    if style != "word-pop":
        print(f"  Background   : {background}" +
              (f" (mood={config.get('sourcing', {}).get('mood', 'auto')})" if background == "ambient" else ""))
    print(f"  Aspect       : {aspect}  ({dims})")
    print(f"  Output       : {args.output}")
    print("=" * 60 + "\n")

    # ── Module 1: Sourcing ──────────────────────────────────────
    print("[1/4] Sourcing — downloading audio (and video/B-roll if needed)...")
    emit("stage", id="source", state="start")
    from modules.sourcing import download_audio, download_video, fetch_cinematic_clips

    audio_path = download_audio(
        url=args.url,
        start_time=args.start_time,
        duration=config["video"]["duration"],
        output_path="tmp/audio.mp3",
    )

    clips, background_path, video_path = None, None, None
    if style == "word-pop":
        n_clips = config.get("sourcing", {}).get("clips_per_video", 8)
        mood = (config.get("sourcing", {}).get("mood") or "auto") if args.mood else "auto"
        if mood != "auto":
            # an explicitly chosen mood (--mood waterfall) wins over the generic queries
            from modules.sourcing import fetch_nature_clips
            _W = 1920 if aspect == "landscape" else 1080
            clips = fetch_nature_clips(config, mood, aspect, _W, n=n_clips) or fetch_cinematic_clips(config, n_clips=n_clips)
        else:
            clips = fetch_cinematic_clips(config, n_clips=n_clips)
        background_path = clips[0] if clips else None
        print(f"    B-roll clips: {len(clips)} clip(s) fetched")
    elif background == "video":
        video_path = download_video(
            url=args.url,
            start_time=args.start_time,
            duration=config["video"]["duration"],
            output_path="tmp/source_video.mp4",
        )
        print(f"    Video      : {video_path}")
    # ambient backgrounds are built at render time (they follow the audio)

    # F8: trust the real clip length, not the requested one (short sources).
    try:
        _probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", audio_path],
            capture_output=True, text=True, check=True).stdout.strip()
        _real = float(_probe)
        if 0 < _real < config["video"]["duration"]:
            print(f"    Audio is {_real:.2f}s, shorter than requested "
                  f"{config['video']['duration']}s; using {_real:.2f}s")
            config["video"]["duration"] = round(_real, 3)
    except (subprocess.SubprocessError, ValueError, OSError):
        pass

    print(f"    Audio      : {audio_path}\n")
    emit("stage", id="source", state="done")

    # ── Module 2: Text & Synchronization ────────────────────────
    print("[2/4] Sync — transcribing & aligning Quranic text...")
    emit("stage", id="sync", state="start")
    from modules.sync import build_timed_words

    timed_words_path = build_timed_words(
        audio_path=audio_path,
        config=config,
        output_path="tmp/timed_words.json",
        surah=args.surah,
        start_ayah=args.start_ayah,
        end_ayah=args.end_ayah,
        word_pop=(style == "word-pop"),
    )
    print(f"    Timed words: {timed_words_path}\n")
    emit("stage", id="sync", state="done")

    # ── QA report: what was recited, how sure we are, may it be published ──
    import json

    from modules.qa import build_report, format_summary, write_report

    with open(timed_words_path, encoding="utf-8") as f:
        _timed = json.load(f)
    with open("tmp/sync_meta.json", encoding="utf-8") as f:
        _meta = json.load(f)
    qa_report = build_report(_timed, _meta, config["video"].get("duration"), config.get("qa"))
    qa_path = os.path.splitext(args.output)[0] + ".qa.json"
    os.makedirs(os.path.dirname(qa_path) or ".", exist_ok=True)
    write_report(qa_report, qa_path)
    print("    " + format_summary(qa_report).replace("\n", "\n    "))
    print(f"    QA file    : {qa_path}\n")

    det = _meta.get("detection") or {}
    emit("detected", surah=_meta["surah"], ayah_start=_meta["start_ayah"], ayah_end=_meta["end_ayah"],
         manual=bool(_meta.get("manual")), confidence=det.get("score"), margin=det.get("margin"),
         candidates=([{"surah": _meta["surah"], "score": det["score"]},
                      {"surah": det.get("runner_up_surah"), "score": det.get("runner_up_score")}] if det else []))
    emit("segments", segments=[{"ref": r["ref"], "start_s": r["start_s"], "end_s": r["end_s"], "repeat": r["repeat"]}
                               for r in qa_report["strip"]])
    for g in qa_report["gates"]:
        emit("issue", level="blocking", code=g["gate"], t_s=g.get("t_s"), message=g["message"])
    for w in qa_report["warnings"]:
        emit("issue", level="warning", code=w["warning"], t_s=w.get("t_s"), message=w["message"])

    # ── Module 3: Video Rendering ────────────────────────────────
    print(f"[3/4] Render — compositing {dims} video (style={style})...")
    emit("stage", id="render", state="start")
    from modules.renderer import render_video

    output_path = render_video(
        background_path=background_path,
        audio_path=audio_path,
        timed_words_path=timed_words_path,
        config=config,
        output_path=args.output,
        style=style,
        clips=clips,
        background_mode=background,
        video_path=video_path,
    )
    print(f"    Output     : {output_path}\n")
    emit("stage", id="render", state="done")
    emit("done", mp4=output_path, qa_json=qa_path, duration_s=config["video"].get("duration"),
         size_bytes=os.path.getsize(output_path))

    # ── Module 4: TikTok Upload ──────────────────────────────────
    if args.no_upload or not args.upload:
        print("[4/4] Upload — skipped (pass --upload to post; experimental)")
    elif aspect == "landscape":
        print("[4/4] Upload — skipped (landscape render; TikTok is portrait-only here)")
    elif not qa_report["upload_allowed"]:
        print("[4/4] Upload — REFUSED by QA gates (see report above). Fix the cause or review manually.")
    else:
        print("[4/4] Upload — posting to TikTok...")

        from modules.uploader import upload_to_tiktok
        from modules.sync import get_surah_name

        surah = args.surah
        if surah is None:
            # Auto-detected by the sync module — read it back
            with open("tmp/sync_meta.json", "r", encoding="utf-8") as f:
                surah = json.load(f)["surah"]

        surah_name_ar, surah_name_en = get_surah_name(surah)
        caption = config["tiktok"]["caption"].format(
            surah_name_ar=surah_name_ar,
            surah_name_en=surah_name_en,
        )
        hashtags = config["tiktok"]["hashtags"]

        url = upload_to_tiktok(
            video_path=output_path,
            cookies_file=config["tiktok"]["cookies_file"],
            caption=f"{caption}\n{hashtags}",
            privacy=config["tiktok"]["privacy"],
        )
        print(f"    Posted     : {url}\n")

    # ── Cleanup — per-run tmp artifacts no longer needed once output exists ──
    clean_tmp()

    print("=" * 60)
    print("  Done! Video saved to:", output_path)
    print("=" * 60 + "\n")


def classify_error(exc: BaseException) -> dict:
    """Map an exception to the small set of error codes a front-end can explain."""
    from modules.errors import classify
    return classify(exc)


def main():
    try:
        run()
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — report, then fail loudly
        import traceback

        from modules.errors import message

        info = classify_error(e)
        emit("error", message=str(e)[:500], **info)
        # The web app (TILAWA_EVENTS=1) keeps the full trace in its log view.
        if os.environ.get("TILAWA_VERBOSE") or os.environ.get("TILAWA_EVENTS") or "--verbose" in sys.argv:
            traceback.print_exc()
        print(f"\nError: {message(e, info)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
