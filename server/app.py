"""Tilawa local server: serves the web app and a small API over the QuranAI pipeline.

Run with:  python -m server        (see ./tilawa)
"""
import json
import shutil
import subprocess
from pathlib import Path

import asyncio
import threading

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles

from modules import quran_text

from . import checks, history, settings_store
from .runner import runner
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
class LookIn(BaseModel):
    style: str = "Mushaf"
    aspect: str = "Portrait"
    background: str = "Nature footage"
    mood: str = "Auto"


class JobIn(BaseModel):
    url: str = Field(max_length=500)
    start: str = Field(pattern=r"^(\d+:)?\d{1,2}:\d{2}$")
    length: str = Field(pattern=r"^(\d+:)?\d{1,2}:\d{2}$")
    surah: int | None = None
    start_ayah: int | None = None
    end_ayah: int | None = None
    look: LookIn = LookIn()


@app.post("/api/jobs")
def start_job(body: JobIn):
    try:
        quran_text.validate_range(body.surah, body.start_ayah, body.end_ayah)
    except ValueError as e:
        raise HTTPException(422, str(e))
    for k, allowed in settings_store.LOOK_CHOICES.items():
        if getattr(body.look, k) not in allowed:
            raise HTTPException(422, f"Unknown {k}: {getattr(body.look, k)}")
    if not body.url.lower().startswith(("http://", "https://")):
        body.url = "https://" + body.url
    job = runner.submit(body.model_dump())
    return {"id": job.id}


@app.get("/api/jobs")
def jobs():
    live = [j.summary() for j in runner.live()]
    hist = history.scan(settings_store.load()["output_dir"])
    return live + hist


def _failed_record(job_id: str):
    d = Path(settings_store.load()["output_dir"]).expanduser()
    f = d / f"{job_id}.failed.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None


@app.get("/api/jobs/{job_id}")
def job_detail(job_id: str):
    job = runner.get(job_id)
    if job:
        return {"id": job.id, "state": job.state, "final_id": job.final_id, "title": job.title, "ref": job.ref,
                "text": job.text(), "stage": job.stage, "stage_pct": job.stage_pct, "overall": job.overall,
                "started_at": job.started or job.created, "error": job.error,
                "events": job.events, "log": "\n".join(job.log[-400:]) if job.state == "failed" else None,
                "req": job.req}
    rec = _failed_record(job_id)
    if rec:
        return {"id": rec["id"], "state": "failed", "title": rec["title"], "ref": rec["ref"], "error": rec["error"],
                "stage": rec.get("stage"), "stage_pct": rec.get("stage_pct", 0), "started_at": rec.get("started_at"),
                "stages": rec.get("stages", {}), "log": "\n".join(rec.get("log", [])), "events": [],
                "req": rec.get("req")}
    d = Path(settings_store.load()["output_dir"]).expanduser()
    qa = d / f"{job_id}.qa.json"
    if qa.is_file():
        return {"id": job_id, "state": "done", "qa": json.loads(qa.read_text(encoding="utf-8")),
                "video": f"/api/jobs/{job_id}/video", "file": f"{job_id}.mp4",
                "size_bytes": (d / f"{job_id}.mp4").stat().st_size if (d / f"{job_id}.mp4").exists() else None}
    raise HTTPException(404, "no such job")


@app.get("/api/jobs/{job_id}/events")
async def job_events(job_id: str):
    job = runner.get(job_id)
    if not job:
        raise HTTPException(404, "no such live job")

    async def stream():
        i = 0
        while True:
            while i < len(job.events):
                yield f"data: {json.dumps(job.events[i], ensure_ascii=False)}\n\n"
                i += 1
            if job.state in ("done", "failed", "cancelled") and i >= len(job.events):
                yield "event: end\ndata: {}\n\n"
                return
            await asyncio.sleep(0.3)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/jobs/{job_id}/log")
def job_log(job_id: str):
    job = runner.get(job_id)
    if job:
        return PlainTextResponse("\n".join(job.log))
    rec = _failed_record(job_id)
    if rec:
        return PlainTextResponse("\n".join(rec.get("log", [])))
    raise HTTPException(404, "no log")


@app.post("/api/jobs/{job_id}/cancel")
def job_cancel(job_id: str):
    if not runner.cancel(job_id):
        raise HTTPException(409, "not running")
    return {"ok": True}


@app.get("/api/jobs/{job_id}/video")
def job_video(job_id: str):
    f = Path(settings_store.load()["output_dir"]).expanduser() / f"{job_id}.mp4"
    if not f.is_file() or "/" in job_id or ".." in job_id:
        raise HTTPException(404, "no video")
    return FileResponse(f, media_type="video/mp4", filename=f.name)


# ── Model downloads (first run) ───────────────────────────────────────
_downloads: dict = {}


def _download(model: dict):
    try:
        from huggingface_hub import snapshot_download

        snapshot_download(model["repo"], allow_patterns=["*.json", "*.txt", "model.safetensors"])
    except Exception as e:  # noqa: BLE001
        _downloads[model["id"]] = f"{type(e).__name__}: {e}"
    else:
        _downloads.pop(model["id"], None)


@app.post("/api/setup/models/download")
def download_models():
    started = []
    for m in checks.models():
        if m["ready"] or (m["id"] in _downloads and _downloads[m["id"]] == "running"):
            continue
        _downloads[m["id"]] = "running"
        threading.Thread(target=_download, args=(m,), daemon=True).start()
        started.append(m["id"])
    return {"started": started}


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
