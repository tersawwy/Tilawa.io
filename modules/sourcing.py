"""
Module 1 — Sourcing
Downloads the trimmed audio (and, for --background video, the matching video
section) from YouTube, and fetches cinematic B-roll clips (Pexels preferred,
Pixabay-with-quality-filters as fallback, generated gradient last resort).
"""

import os
import random
import subprocess
from pathlib import Path
from typing import Optional

import requests


# ─────────────────────────────────────────────────────────────
# YouTube Audio Download
# ─────────────────────────────────────────────────────────────

def download_audio(
    url: str,
    start_time: str,
    duration: int,
    output_path: str,
) -> str:
    """
    Download a trimmed audio segment from a YouTube video using yt-dlp.

    Args:
        url:         YouTube video URL.
        start_time:  Start offset as "HH:MM:SS" or "SS".
        duration:    Number of seconds to extract.
        output_path: Where to save the resulting mp3.

    Returns:
        Absolute path to the saved mp3 file.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    # Convert HH:MM:SS → total seconds for yt-dlp's --download-sections
    start_secs = _hms_to_seconds(start_time)
    end_secs = start_secs + duration
    section = f"*{start_secs}-{end_secs}"

    # yt-dlp extracts best audio, then ffmpeg trims it to the section
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "0",          # best quality
        "--download-sections", section,
        "--force-keyframes-at-cuts",
        "-o", output_path,
        url,
    ]

    print(f"    Running yt-dlp (section {start_secs}s–{end_secs}s)...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        # Section downloads stream straight from googlevideo through ffmpeg,
        # which YouTube intermittently 403s. Fall back to fetching the whole
        # audio track with yt-dlp's own downloader and trimming locally.
        print("    Section download failed — downloading full audio and trimming...")
        _download_full_and_trim(url, start_secs, duration, output_path, result.stderr)

    if not os.path.exists(output_path):
        raise FileNotFoundError(
            f"yt-dlp did not produce expected output at: {output_path}"
        )

    return os.path.abspath(output_path)


def _download_full_and_trim(url: str, start_secs: int, duration: float,
                            output_path: str, first_error: str):
    full_tmpl = os.path.join(os.path.dirname(output_path) or ".", "_full_audio.%(ext)s")
    result = subprocess.run(
        ["yt-dlp", "--no-playlist", "-f", "bestaudio", "-o", full_tmpl, "--print", "after_move:filepath", url],
        capture_output=True, text=True,
    )
    full_path = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
    if result.returncode != 0 or not os.path.exists(full_path):
        raise RuntimeError(f"yt-dlp failed:\n{first_error}\n--- full download ---\n{result.stderr}")
    try:
        trim = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", str(start_secs), "-t", str(duration),
             "-i", full_path, "-vn", "-c:a", "libmp3lame", "-q:a", "0", output_path],
            capture_output=True, text=True,
        )
        if trim.returncode != 0:
            raise RuntimeError(f"ffmpeg trim failed:\n{trim.stderr}")
    finally:
        os.remove(full_path)


def download_video(url: str, start_time: str, duration: float, output_path: str) -> str:
    """Download the matching section of the YouTube video itself (video only,
    ≤720p — it gets blurred, so more resolution is wasted) for the
    ``--background video`` mode."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    start_secs = _hms_to_seconds(start_time)
    fmt = "bv*[height<=720][ext=mp4]/bv*[height<=720]/b[height<=720]/b"
    cmd = [
        "yt-dlp", "--no-playlist", "-f", fmt,
        "--download-sections", f"*{start_secs}-{start_secs + duration}",
        "--force-keyframes-at-cuts", "--remux-video", "mp4",
        "-o", output_path, url,
    ]
    print(f"    Running yt-dlp for video (section {start_secs}s–{start_secs + duration}s)...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not os.path.exists(output_path):
        print("    Section download failed — downloading full video and trimming...")
        full_tmpl = os.path.join(os.path.dirname(output_path) or ".", "_full_video.%(ext)s")
        full = subprocess.run(
            ["yt-dlp", "--no-playlist", "-f", fmt, "-o", full_tmpl,
             "--print", "after_move:filepath", url],
            capture_output=True, text=True,
        )
        full_path = full.stdout.strip().splitlines()[-1] if full.stdout.strip() else ""
        if full.returncode != 0 or not os.path.exists(full_path):
            raise RuntimeError(f"yt-dlp video download failed:\n{result.stderr}\n{full.stderr}")
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", str(start_secs), "-t", str(duration),
                 "-i", full_path, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                 output_path],
                check=True,
            )
        finally:
            os.remove(full_path)
    return os.path.abspath(output_path)


# ─────────────────────────────────────────────────────────────
# Multi-Clip Cinematic Background Fetcher
# ─────────────────────────────────────────────────────────────

def fetch_cinematic_clips(config: dict, n_clips: int = 8) -> list:
    """
    Fetch up to n_clips cinematic background videos and cache them to tmp/broll/.

    On subsequent runs, already-downloaded clips are reused and no API calls are
    made as long as the cache already contains enough clips.  Delete tmp/broll/
    to force a fresh download.

    Priority (only used when more clips are needed):
      1. Pexels API  (if sourcing.pexels_api_key is set)
      2. Pixabay API (if sourcing.pixabay_api_key is set), with quality filters
      3. Solid black fallback (always works, no API key required)

    Returns a list of absolute local file paths.
    """
    sc = config.get("sourcing", {})
    queries    = sc.get("background_queries", [config.get("background", {}).get("search_query", "nature")])
    min_width  = sc.get("min_clip_width", 1920)
    cache_dir  = Path("tmp/broll")
    cache_dir.mkdir(parents=True, exist_ok=True)

    # ── Collect any clips already on disk (from previous runs) ──
    cached = sorted(
        str(p.resolve())
        for p in cache_dir.glob("*.mp4")
        if p.stat().st_size > 0
    )

    if len(cached) >= n_clips:
        print(f"    B-roll cached — reusing {len(cached)} clip(s) from {cache_dir}")
        return cached[:n_clips]

    # Need more clips — hit the API for the remainder
    clips: list = list(cached)   # start from what we have
    need = n_clips - len(clips)

    pexels_key  = os.environ.get("PEXELS_API_KEY") or sc.get("pexels_api_key", "")
    pixabay_key = os.environ.get("PIXABAY_API_KEY") or sc.get("pixabay_api_key", "") or config.get("background", {}).get("pixabay_api_key", "")

    if pexels_key:
        print(f"    Fetching {need} clip(s) from Pexels...")
        clips += _pexels_fetch(pexels_key, queries, need, min_width, cache_dir)

    need = n_clips - len(clips)
    if need > 0 and pixabay_key and pixabay_key not in ("YOUR_FREE_PIXABAY_KEY", ""):
        print(f"    Fetching {need} clip(s) from Pixabay (quality-filtered)...")
        clips += _pixabay_fetch_quality(pixabay_key, queries, need, min_width, cache_dir)

    need = n_clips - len(clips)
    if need > 0:
        print(f"    Generating {need} solid-black fallback clip(s)...")
        clips += _generate_fallback_clips(need, cache_dir)

    print(f"    B-roll ready: {len(clips)} clip(s) in {cache_dir}")
    return clips


# ─────────────────────────────────────────────────────────────
# Keep the footage cache small
# ─────────────────────────────────────────────────────────────

def _probe_clip(path: str) -> Optional[dict]:
    import json as _json
    import subprocess
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height:format=duration", "-of", "json", path],
            capture_output=True, text=True, check=True).stdout
        d = _json.loads(out)
        st = d["streams"][0]
        return {"w": int(st["width"]), "h": int(st["height"]), "dur": float(d["format"]["duration"]),
                "size": os.path.getsize(path)}
    except Exception:
        return None


def shrink_clip(path: str, W: int, H: int, max_seconds: float = 40.0) -> bool:
    """Re-encode a footage clip to what a W×H video can use, in place.

    Pixabay serves 4K landscape clips of 30-60 s (300-400 MB each) for portrait frames. The
    renderer scales a clip to cover the frame and crops the centre (with a 6% pan margin), so
    most of a wide clip is never shown. The clip is therefore cropped to the centre region
    with a 15% margin, scaled to just cover the frame plus the pan margin (never below it),
    cut to ``max_seconds`` and stripped of audio. Returns True when the file was rewritten;
    if anything fails the original is kept.
    """
    import subprocess

    info = _probe_clip(path)
    if not info:
        return False
    w, h = info["w"], info["h"]
    aspect = W / H
    # keep only the centre the renderer can show (+15%) when the clip is wider than the frame
    cw = min(w, int(round(h * aspect * 1.15 / 2)) * 2) if w / h > aspect * 1.2 else w
    need_w, need_h = W * 1.07, H * 1.07                       # frame + pan margin
    factor = min(1.0, max(need_w / cw, need_h / h))
    nw, nh = int(round(cw * factor / 2)) * 2, int(round(h * factor / 2)) * 2
    heavy = info["size"] / max(info["dur"], 1.0) > 1_200_000   # > ~10 Mbit/s
    if cw >= w and factor >= 0.97 and info["dur"] <= max_seconds + 1 and not heavy:
        return False                                           # already small enough
    if cw < w and factor >= 0.97 and w <= cw * 1.02 and info["dur"] <= max_seconds + 1 and not heavy:
        return False
    vf = (f"crop={cw}:{h}:(iw-{cw})/2:0," if cw < w else "") + f"scale={nw}:{nh}"
    tmp = path + ".small.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", path, "-t", f"{max_seconds:.2f}", "-an",
           "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp]
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        if os.path.getsize(tmp) < info["size"]:
            os.replace(tmp, path)
            return True
    except Exception as e:
        print(f"      Could not shrink {os.path.basename(path)}: {e}")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return False


def prune_cache(root: Path, limit_gb: float, keep=()) -> int:
    """Delete the least recently used footage clips under ``root`` until it is under
    ``limit_gb``. Clips in ``keep`` are never deleted. Returns bytes freed. The clips are
    only a cache: a deleted one is downloaded again the next time its mood is used."""
    keep = {str(Path(k).resolve()) for k in keep}
    files = [p for p in Path(root).rglob("*.mp4") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    limit = int(limit_gb * 1e9)
    freed = 0
    for p in sorted(files, key=lambda p: p.stat().st_mtime):
        if total <= limit:
            break
        if str(p.resolve()) in keep:
            continue
        size = p.stat().st_size
        try:
            p.unlink()
        except OSError:
            continue
        total -= size
        freed += size
    return freed


def fetch_nature_clips(config: dict, mood: str, orientation: str, W: int, n: int = 6) -> list:
    """Calm nature clips for one mood (rain, mountains, sky...), from a
    persistent per-mood pool in cache/nature/<orientation>/<mood>/ that
    survives clean_tmp(). The pool is topped up from Pexels to
    sourcing.mood_pool clips; each video uses a random n of them, so videos
    vary without re-downloading. Returns [] when nothing is available."""
    sc = config.get("sourcing", {}) or {}
    moods = sc.get("moods") or {}
    queries = list(moods.get(mood) or sc.get("background_queries") or ["nature"])
    pool_size = max(n, int(sc.get("mood_pool", 12)))
    cache_dir = Path("cache/nature") / orientation / mood
    cache_dir.mkdir(parents=True, exist_ok=True)

    H = W * 16 // 9 if orientation == "portrait" else W * 9 // 16
    pool = sorted(str(p.resolve()) for p in cache_dir.glob("*.mp4") if p.stat().st_size > 0)
    pixabay_key = os.environ.get("PIXABAY_API_KEY") or sc.get("pixabay_api_key", "")
    pexels_key = os.environ.get("PEXELS_API_KEY") or sc.get("pexels_api_key", "")
    fetched = False
    if len(pool) < pool_size and pixabay_key:
        print(f"    Fetching {pool_size - len(pool)} '{mood}' clip(s) from Pixabay ({orientation})...")
        new = _pixabay_fetch_quality(pixabay_key, queries, pool_size - len(pool), W, cache_dir,
                                     frame=(W, H), skip={Path(p).name for p in pool})
        pool, fetched = sorted(set(pool) | set(new)), True
    if len(pool) < pool_size and pexels_key:
        print(f"    Fetching {pool_size - len(pool)} '{mood}' clip(s) from Pexels ({orientation})...")
        new = _pexels_fetch(pexels_key, queries, pool_size - len(pool), W, cache_dir,
                            orientation=orientation, fit=True, skip={Path(p).name for p in pool})
        pool, fetched = sorted(set(pool) | set(new)), True
    saved = sum(1 for p in pool if shrink_clip(p, W, H))
    if saved:
        print(f"    Shrank {saved} footage clip(s) to the size this video needs")
    if pool and not fetched:
        print(f"    Nature clips cached — {len(pool)} '{mood}' clip(s) in {cache_dir}")
    random.shuffle(pool)
    chosen = pool[:n]
    for p in chosen:                      # mark as recently used (the prune keeps these)
        try:
            os.utime(p)
        except OSError:
            pass
    freed = prune_cache(Path("cache/nature"), float(sc.get("cache_limit_gb", 3)), keep=pool)
    if freed:
        print(f"    Cache over its {sc.get('cache_limit_gb', 3)} GB limit: removed {freed / 1e9:.1f} GB of old footage")
    return chosen


def _pexels_pick_file(video_files: list, min_width: int, orientation: Optional[str] = None,
                      smallest: bool = False) -> Optional[str]:
    """Link of the file to download: at least min_width wide (and of the
    requested orientation, if given). smallest=True takes the lightest file
    that still covers the frame (4K only costs download and decode time)."""
    ok = [
        vf for vf in video_files
        if vf.get("width", 0) >= min_width and vf.get("file_type", "").startswith("video")
        and (orientation is None
             or (orientation == "portrait") == (vf.get("height", 0) > vf.get("width", 0)))
    ]
    if not ok:
        return None
    ok.sort(key=lambda x: x.get("width", 0), reverse=not smallest)
    return ok[0]["link"]


def _pexels_fetch(api_key: str, queries: list, n: int, min_width: int, cache_dir: Path,
                  orientation: str = "portrait", fit: bool = False, skip=()) -> list:
    """Search Pexels and download up to n unique clips (file names in
    ``skip`` are already cached and not counted). fit=True takes the
    lightest file of the requested orientation that covers min_width;
    otherwise the largest file at least min_width wide."""
    PEXELS_VIDEO_API = "https://api.pexels.com/videos/search"
    headers = {"Authorization": api_key}
    collected = []
    seen_ids = set()

    random.shuffle(queries)
    for query in queries:
        if len(collected) >= n:
            break
        try:
            resp = requests.get(
                PEXELS_VIDEO_API,
                headers=headers,
                params={"query": query, "per_page": 15, "orientation": orientation},
                timeout=15,
            )
            resp.raise_for_status()
            videos = resp.json().get("videos", [])
            # Shuffle for variety across runs
            random.shuffle(videos)
            todo = []
            for v in videos:
                if len(collected) + len(todo) >= n:
                    break
                vid_id = v["id"]
                out_path = cache_dir / f"pexels_{vid_id}.mp4"
                if vid_id in seen_ids or out_path.name in skip:
                    continue
                file_url = _pexels_pick_file(v.get("video_files", []), min_width,
                                             orientation if fit else None, smallest=fit)
                if not file_url:
                    continue
                seen_ids.add(vid_id)
                if out_path.exists():
                    collected.append(str(out_path.resolve()))
                else:
                    todo.append((f"Pexels clip {vid_id} ({query})", file_url, out_path))
            collected += _download_many(todo)
        except Exception as e:
            print(f"      Pexels query '{query}' failed: {e}")

    return collected


def _covering_file(files: list, W: int, H: int) -> Optional[str]:
    """URL of the lightest file that fills a W×H frame after a cover-crop
    without upscaling (portrait needs a native portrait clip or ~4K
    landscape). Files are dicts with url/width/height[/size]."""
    ok = [f for f in files
          if f.get("url") and f.get("width") and f.get("height")
          and max(W / f["width"], H / f["height"]) <= 1.0]
    if not ok:
        return None
    return min(ok, key=lambda f: f.get("size") or f["width"] * f["height"])["url"]


_GENERIC_WORDS = {"aerial", "calm", "slow", "cinematic", "moody", "macro", "timelapse",
                  "nature", "landscape", "light"}


def _tags_match(query: str, tags: str) -> bool:
    """True when a meaningful word of the query (singular or plural) is in
    the clip's tags — guards against loosely related search hits."""
    tags = tags.lower()
    words = [w for w in query.lower().split() if len(w) >= 3 and w not in _GENERIC_WORDS]
    return not words or any(w.rstrip("s") in tags for w in words)


def _pixabay_fetch_quality(api_key: str, queries: list, n: int, min_width: int, cache_dir: Path,
                           frame: Optional[tuple] = None, min_duration: int = 10, skip=()) -> list:
    """Search Pixabay with quality filters and download up to n clips.
    With ``frame`` = (W, H) (nature footage), each clip is downloaded at the
    lightest size that covers the frame and clips shorter than
    ``min_duration`` s are skipped (a looped clip visibly jumps); file names
    in ``skip`` are already cached and not counted."""
    collected = []
    seen_ids = set()

    random.shuffle(queries)
    for query in queries:
        if len(collected) >= n:
            break
        try:
            params = {
                "key": api_key,
                "q": query,
                "video_type": "film",
                "per_page": 20,
                "safesearch": "true",
                "order": "popular",
                "editors_choice": "true",
            }
            if frame is None:
                params["min_width"] = min_width
            else:
                # popularity + editors' choice drift off-topic (cows for "rain
                # on window"); Pixabay's default relevance order stays on mood
                del params["order"], params["editors_choice"]
            resp = requests.get(PIXABAY_API_URL, params=params, timeout=15)
            resp.raise_for_status()
            hits = resp.json().get("hits", [])

            # Relax editors_choice if nothing found
            if not hits:
                params.pop("editors_choice")
                resp = requests.get(PIXABAY_API_URL, params=params, timeout=15)
                resp.raise_for_status()
                hits = resp.json().get("hits", [])

            random.shuffle(hits)
            todo = []
            for h in hits:
                if len(collected) + len(todo) >= n:
                    break
                vid_id = h["id"]
                out_path = cache_dir / f"pixabay_{vid_id}.mp4"
                if vid_id in seen_ids or out_path.name in skip:
                    continue
                videos = h.get("videos", {})
                file_url = None
                if frame is not None:
                    if h.get("duration", 0) >= min_duration and _tags_match(query, h.get("tags", "")):
                        file_url = _covering_file(list(videos.values()), *frame)
                else:
                    for quality in ("large", "medium", "small"):
                        vdata = videos.get(quality, {})
                        if vdata.get("url") and vdata.get("width", 0) >= min_width:
                            file_url = vdata["url"]
                            break
                if not file_url:
                    continue
                seen_ids.add(vid_id)
                if out_path.exists():
                    collected.append(str(out_path.resolve()))
                else:
                    todo.append((f"Pixabay clip {vid_id} ({query})", file_url, out_path))
            collected += _download_many(todo)
        except Exception as e:
            print(f"      Pixabay query '{query}' failed: {e}")

    return collected


_FALLBACK_PALETTES = [
    ("0x0d1b2a", "0x274a5c"),   # deep teal
    ("0x1a1030", "0x3a2a5c"),   # indigo dusk
    ("0x1c1408", "0x4a3418"),   # amber dusk
    ("0x0a1a12", "0x2a4a34"),   # forest night
]


def _generate_fallback_clips(n: int, cache_dir: Path) -> list:
    """
    Generate n slowly-drifting gradient clips via ffmpeg — used only when no
    Pexels/Pixabay key is configured. A designed gradient reads as intentional;
    flat black reads as broken/missing, so this is not just a last resort.
    """
    clips = []
    for idx in range(n):
        out_path = cache_dir / f"fallback_{idx}.mp4"
        if not out_path.exists():
            c1, c2 = _FALLBACK_PALETTES[idx % len(_FALLBACK_PALETTES)]
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi",
                "-i",
                f"gradients=s=1080x1920:c0={c1}:c1={c2}:x0=540:y0=200:x1=540:y1=1920:rate=30",
                "-t", "30",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                str(out_path),
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                print(f"      ffmpeg fallback clip {idx} failed: {result.stderr[:200]}")
                continue
        clips.append(str(out_path.resolve()))
    return clips


def _hms_to_seconds(hms: str) -> int:
    """Convert HH:MM:SS or MM:SS or plain seconds string to int seconds."""
    parts = hms.strip().split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    elif len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    else:
        return int(parts[0])


# ─────────────────────────────────────────────────────────────
# Pixabay / download helpers
# ─────────────────────────────────────────────────────────────

PIXABAY_API_URL = "https://pixabay.com/api/videos/"


def _download_file(url: str, output_path: str):
    """Stream-download a file to disk (via a .part file, so an interrupted
    download never leaves a truncated clip in the cache)."""
    part = output_path + ".part"
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(part, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 16):
                    f.write(chunk)
        os.replace(part, output_path)
    finally:
        if os.path.exists(part):
            os.remove(part)


def _download_many(jobs: list, workers: int = 4) -> list:
    """Download [(label, url, Path)] in parallel; return the paths that worked."""
    if not jobs:
        return []
    from concurrent.futures import ThreadPoolExecutor

    def one(job):
        label, url, path = job
        print(f"      Downloading {label}...")
        try:
            _download_file(url, str(path))
            return str(path.resolve())
        except Exception as e:
            print(f"      Download failed for {label}: {e}")
            return None

    with ThreadPoolExecutor(max_workers=min(workers, len(jobs))) as ex:
        return [p for p in ex.map(one, jobs) if p]
