"""Dependency and model checks for the setup screen."""
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import yaml

from .paths import ROOT, hf_cache

# Approximate download sizes, used only until the real size can be read.
APPROX_SIZE = {"ctc": 1_260_000_000, "asr": 290_000_000}


def _ffmpeg() -> dict:
    exe = shutil.which("ffmpeg")
    if not exe:
        return {"id": "ffmpeg", "label": "ffmpeg", "ok": False,
                "detail": "Tilawa needs it to cut audio and build the video. Paste this into Terminal, then check again.",
                "fix": "brew install ffmpeg"}
    try:
        first = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=10).stdout.splitlines()[0]
        ver = first.split()[2] if len(first.split()) > 2 else ""
    except Exception:
        ver = ""
    return {"id": "ffmpeg", "label": "ffmpeg", "ok": True, "detail": f"Found, version {ver}".strip(", ")}


def _encoder() -> dict:
    exe = shutil.which("ffmpeg")
    if not exe:
        return {"id": "encoder", "label": "Video encoder", "ok": False, "detail": "Needs ffmpeg first."}
    try:
        out = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        out = ""
    if "h264_videotoolbox" in out:
        return {"id": "encoder", "label": "Video encoder", "ok": True, "detail": "Hardware encoder found"}
    if "libx264" in out:
        return {"id": "encoder", "label": "Video encoder", "ok": True, "detail": "Software encoder found (slower)"}
    return {"id": "encoder", "label": "Video encoder", "ok": False,
            "detail": "ffmpeg has no H.264 encoder. Reinstall it with the command below, then check again.",
            "fix": "brew reinstall ffmpeg"}


def _chromium() -> dict:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            ok = Path(p.chromium.executable_path).exists()
    except Exception:
        ok = False
    if ok:
        return {"id": "chromium", "label": "Chromium", "ok": True, "detail": "Found"}
    return {"id": "chromium", "label": "Chromium", "ok": False,
            "detail": "Tilawa needs it to draw the text onto the video. Paste this into Terminal, then check again.",
            "fix": "python3 -m playwright install chromium"}


def deps() -> list:
    return [_ffmpeg(), _encoder(), _chromium()]


def _model_ids() -> dict:
    try:
        cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}
    except Exception:
        cfg = {}
    sync = cfg.get("sync", {}) or {}
    return {
        "ctc": sync.get("ctc_model", "jonatasgrosman/wav2vec2-large-xlsr-53-arabic"),
        "asr": sync.get("asr_model", "tarteel-ai/whisper-base-ar-quran"),
    }


def _cache_dir(repo: str) -> Path:
    return hf_cache() / ("models--" + repo.replace("/", "--"))


def _weights(repo: str):
    """(ready, weight_bytes_present). Ready = a config and weights exist in any snapshot."""
    snaps = _cache_dir(repo) / "snapshots"
    if not snaps.is_dir():
        return False, 0
    names = {}
    for f in snaps.glob("*/*"):
        names[f.name] = f.resolve().stat().st_size if f.exists() else 0
    has_config = "config.json" in names
    w = names.get("model.safetensors") or names.get("pytorch_model.bin") or 0
    return bool(has_config and w), w


def _partial_bytes(repo: str) -> int:
    blobs = _cache_dir(repo) / "blobs"
    if not blobs.is_dir():
        return 0
    return sum(p.stat().st_size for p in blobs.iterdir() if p.is_file())


@lru_cache(maxsize=8)
def _remote_size(repo: str):
    try:
        from huggingface_hub import HfApi

        info = HfApi().model_info(repo, files_metadata=True)
        sizes = {s.rfilename: (s.size or 0) for s in info.siblings}
        weights = sizes.get("model.safetensors") or sizes.get("pytorch_model.bin") or 0
        small = sum(v for k, v in sizes.items() if k.endswith((".json", ".txt")))
        return weights + small
    except Exception:
        return None


def models() -> list:
    ids = _model_ids()
    labels = {"ctc": "Word timing", "asr": "Surah detection"}
    out = []
    for key in ("asr", "ctc"):
        repo = ids[key]
        ready, w = _weights(repo)
        size = w if ready else (_remote_size(repo) or APPROX_SIZE[key])
        done = size if ready else min(_partial_bytes(repo), size)
        out.append({"id": key, "label": labels[key], "repo": repo, "size_bytes": int(size),
                    "done_bytes": int(done), "ready": ready})
    return out


def integrity() -> dict:
    """Does the bundled Quran text still match its recorded checksum?"""
    from modules import quran_text

    try:
        recorded = Path(quran_text.SUMS_FILE).read_text(encoding="utf-8").split()[0]
        current = quran_text.checksum()
    except Exception as e:  # missing file counts as a failure
        return {"ok": False, "current": None, "recorded": None, "error": str(e)}
    return {"ok": recorded == current, "current": current, "recorded": recorded}
