"""Tilawa local server: serves the web app and a small API over the QuranAI pipeline.

Run with:  python -m server        (see ./tilawa)
"""
import json
import shutil
import subprocess
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from modules import quran_text

from . import checks, history, settings_store
from .paths import WEB_DIST

app = FastAPI(title="Tilawa", docs_url=None, redoc_url=None)


# ── Quran source ──────────────────────────────────────────────────────
@app.get("/api/surahs")
def surahs():
    """Names and ayah counts straight from the bundled, checksum-verified Quran text."""
    out = []
    for n in range(1, quran_text.SURAH_COUNT + 1):
        ar, en = quran_text.surah_name(n)
        out.append({"number": n, "name": en, "name_ar": ar, "ayahs": quran_text.ayah_count(n)})
    return out


# ── Settings ──────────────────────────────────────────────────────────
@app.get("/api/settings")
def get_settings():
    return settings_store.public(settings_store.load())


@app.put("/api/settings")
def put_settings(patch: dict = Body(...)):
    return settings_store.public(settings_store.update(patch))


@app.post("/api/choose-folder")
def choose_folder():
    """Native macOS folder picker."""
    try:
        r = subprocess.run(
            ["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose where Tilawa saves videos")'],
            capture_output=True, text=True, timeout=300,
        )
    except Exception:
        return {"path": None}
    path = r.stdout.strip().rstrip("/") if r.returncode == 0 else None
    return {"path": path or None}


# ── Setup (tools, models, first-run notice) ───────────────────────────
@app.get("/api/setup")
def setup():
    out = Path(settings_store.load()["output_dir"]).expanduser()
    probe = out if out.exists() else Path.home()
    return {
        "deps": checks.deps(),
        "models": checks.models(),
        "free_bytes": shutil.disk_usage(probe).free,
        "accepted_notice": settings_store.load()["accepted_notice"],
    }


@app.post("/api/setup/accept")
def accept():
    settings_store.accept_notice()
    return {"ok": True}


# ── Link check ────────────────────────────────────────────────────────
@app.get("/api/probe")
def probe(url: str = Query(..., max_length=500)):
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    try:
        r = subprocess.run(
            ["yt-dlp", "--no-playlist", "--skip-download", "--dump-single-json", "--no-warnings", url],
            capture_output=True, text=True, timeout=45,
        )
    except FileNotFoundError:
        raise HTTPException(500, "yt-dlp is not installed")
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "timeout")
    if r.returncode != 0:
        raise HTTPException(422, "unavailable")
    info = json.loads(r.stdout)
    return {"title": info.get("title", ""), "duration_s": float(info.get("duration") or 0)}


# ── Jobs ──────────────────────────────────────────────────────────────
@app.get("/api/jobs")
def jobs():
    return history.scan(settings_store.load()["output_dir"])


# ── Web app (built static files) with SPA fallback ────────────────────
if WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "not found"}, status_code=404)
        f = (WEB_DIST / path).resolve()
        if path and f.is_file() and WEB_DIST in f.parents:
            return FileResponse(f)
        return FileResponse(WEB_DIST / "index.html")
