"""Job runner: one pipeline run at a time, the rest wait in a queue.

Each job is a subprocess of main.py (never reimplemented here, never uploading).
Its stdout is turned into events: structured ones (TILAWA_EVENT lines, see
modules/events.py) pass through; a few plain log lines are parsed for the
detail the pipeline does not report itself (footage downloads, sync steps).
"""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from modules import quran_text

from . import looks, settings_store
from .paths import ROOT

# Share of the whole run each stage represents (for the overall bar and tab title).
WEIGHTS = {"source": (0, 5), "sync": (5, 45), "render": (45, 100)}
STAGE_WORD = {"source": "Sourcing", "sync": "Syncing", "render": "Rendering"}
EVENT_PREFIX = "TILAWA_EVENT "


def _hms(sec: int) -> str:
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def _secs(clock: str) -> int:
    parts = [int(p) for p in clock.split(":")]
    out = 0
    for p in parts:
        out = out * 60 + p
    return out


@dataclass
class Job:
    id: str
    req: dict
    state: str = "queued"                  # queued | running | done | failed | cancelled
    created: float = field(default_factory=time.time)
    started: Optional[float] = None
    finished: Optional[float] = None
    events: List[dict] = field(default_factory=list)
    log: List[str] = field(default_factory=list)
    proc: Optional[subprocess.Popen] = None
    final_id: Optional[str] = None
    title: str = "New Video"
    ref: str = ""
    error: Optional[dict] = None
    stage: str = "source"
    stage_pct: int = 0
    overall: float = 0.0
    strip: Optional[list] = None
    ticks: list = field(default_factory=list)
    footage_total: int = 0
    footage_done: int = 0
    cancel_requested: bool = False

    # ── events ────────────────────────────────────────────────────
    def push(self, ev: dict) -> None:
        ev.setdefault("t", round(time.time() - (self.started or self.created), 1))
        self.events.append(ev)

    def set_progress(self, stage: str, pct: int, detail: str = "") -> None:
        lo, hi = WEIGHTS[stage]
        self.stage, self.stage_pct = stage, pct
        self.overall = round((lo + (hi - lo) * pct / 100) / 100, 3)
        self.push({"type": "progress", "stage": stage, "pct": pct, "detail": detail, "overall": self.overall})

    # ── what the sidebar shows ────────────────────────────────────
    def text(self) -> str:
        if self.state == "queued":
            return "Queued"
        word = STAGE_WORD.get(self.stage, "Working")
        return f"{word} {self.stage_pct}%" if self.stage_pct else word

    def summary(self) -> dict:
        durs = [max(r["end_s"] - r["start_s"], 0.1) for r in self.strip] if self.strip else None
        return {
            "id": self.id, "title": self.title, "ref": self.ref,
            "status": "queued" if self.state == "queued" else "run",
            "text": self.text(), "durs": durs,
            "reps": [i + 1 for i, r in enumerate(self.strip or []) if r["repeat"]],
            "ticks": self.ticks, "prog": self.overall if self.state == "running" else None,
        }


class Runner:
    def __init__(self) -> None:
        self.jobs: dict = {}
        self.queue: List[Job] = []
        self.cv = threading.Condition()
        self.worker = threading.Thread(target=self._loop, daemon=True, name="tilawa-runner")
        self.worker.start()

    # ── public API ────────────────────────────────────────────────
    def submit(self, req: dict) -> Job:
        job = Job(id=time.strftime("run-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}", req=req)
        with self.cv:
            ahead = len(self.queue) + (1 if self.running() else 0)
            self.jobs[job.id] = job
            self.queue.append(job)
            job.push({"type": "queued", "ahead": ahead})
            self.cv.notify()
        return job

    def running(self) -> Optional[Job]:
        return next((j for j in self.jobs.values() if j.state == "running"), None)

    def get(self, job_id: str) -> Optional[Job]:
        return self.jobs.get(job_id)

    def live(self) -> List[Job]:
        """Jobs that belong in the sidebar now: queued and running ones."""
        return sorted((j for j in self.jobs.values() if j.state in ("queued", "running")), key=lambda j: j.created, reverse=True)

    def cancel(self, job_id: str) -> bool:
        job = self.jobs.get(job_id)
        if not job or job.state not in ("queued", "running"):
            return False
        job.cancel_requested = True
        with self.cv:
            if job in self.queue:
                self.queue.remove(job)
                job.state = "cancelled"
                job.push({"type": "cancelled"})
                return True
        if job.proc and job.proc.poll() is None:
            try:
                os.killpg(job.proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        return True

    # ── worker ────────────────────────────────────────────────────
    def _loop(self) -> None:
        while True:
            with self.cv:
                while not self.queue:
                    self.cv.wait()
                job = self.queue.pop(0)
            try:
                self._run(job)
            except Exception as e:  # runner bug: surface as a failed job, keep serving
                job.error = {"code": "unknown", "message": f"{type(e).__name__}: {e}"}
                self._finish_failed(job)

    def _command(self, job: Job, out: Path) -> List[str]:
        r, look = job.req, job.req["look"]
        cmd = [sys.executable, "main.py", "--url", r["url"], "--no-upload", "--output", str(out),
               "--start-time", _hms(_secs(r["start"])), "--duration", str(_secs(r["length"])),
               "--style", "word-pop" if look["style"] == "Word-pop" else "mushaf",
               "--aspect", look["aspect"].lower(),
               "--background", "video" if look["background"].startswith("Source") else "ambient"]
        if look["background"] == "Nature footage":
            cmd += ["--mood", looks.key(look["mood"])]
        # "Night Blue" -> nightblue: single lowercase word, matches ayah_layer.TEXT_THEMES keys
        cmd += ["--text-theme", looks.key(look.get("text_theme", "Classic"))]
        if r.get("surah"):
            cmd += ["--surah", str(r["surah"]), "--start-ayah", str(r["start_ayah"]), "--end-ayah", str(r["end_ayah"])]
        return cmd

    def _run(self, job: Job) -> None:
        cfg = settings_store.load()
        out_dir = Path(cfg["output_dir"]).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{job.id}.mp4"
        env = {**os.environ, "TILAWA_EVENTS": "1", "PYTHONUNBUFFERED": "1", **settings_store.key_env(cfg)}
        job.state, job.started = "running", time.time()
        job.push({"type": "started"})
        job.proc = subprocess.Popen(
            self._command(job, out), cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1, start_new_session=True,
        )
        for raw in job.proc.stdout:
            line = raw.rstrip("\n")
            if line.startswith(EVENT_PREFIX):
                self._on_event(job, json.loads(line[len(EVENT_PREFIX):]))
            else:
                job.log.append(line)
                self._on_log(job, line)
        code = job.proc.wait()
        job.finished = time.time()

        if job.cancel_requested:
            job.state = "cancelled"
            job.push({"type": "cancelled"})
            out.unlink(missing_ok=True)
            out.with_suffix(".qa.json").unlink(missing_ok=True)
            return
        done = next((e for e in job.events if e["type"] == "done"), None)
        if code == 0 and done and out.exists():
            self._finish_done(job, out, done)
        else:
            if job.error is None:
                job.error = self._error_from_log(job)
            out.unlink(missing_ok=True)
            out.with_suffix(".qa.json").unlink(missing_ok=True)
            self._finish_failed(job)

    # ── event handling ────────────────────────────────────────────
    def _on_event(self, job: Job, ev: dict) -> None:
        t = ev.get("type")
        if t == "stage":
            sid = ev["id"]
            if ev["state"] == "start":
                job.stage, job.stage_pct = sid, 0
                job.set_progress(sid, 0, {"source": "Downloading the recitation", "sync": "Listening to the recitation",
                                          "render": "Getting footage"}[sid])
            else:
                job.set_progress(sid, 100, "")
            job.push({"type": "stage", "id": sid, "state": ev["state"]})
            return
        if t == "progress":
            # ffmpeg compose is the last 40% of the render stage
            pct = 60 + int(ev["pct"] * 0.4) if ev.get("detail") == "compose" else ev["pct"]
            job.set_progress(ev["stage"], pct, "Drawing the video" if ev.get("detail") == "compose" else ev.get("detail", ""))
            return
        if t == "detected":
            name = quran_text.surah_name(int(ev["surah"]))[1]
            job.title = name
            job.ref = f"{ev['surah']}:{ev['ayah_start']}" + (f"–{ev['ayah_end']}" if ev["ayah_end"] != ev["ayah_start"] else "")
        elif t == "segments":
            job.strip = ev["segments"]
        elif t == "issue" and ev.get("t_s") is not None:
            job.ticks.append({"t": ev["t_s"], "kind": "b" if ev["level"] == "blocking" else "w"})
        elif t == "error":
            job.error = {k: v for k, v in ev.items() if k != "type"}
        job.push(ev)

    def _on_log(self, job: Job, line: str) -> None:
        s = line.strip()
        m = re.search(r"Fetching (\d+) '?[\w ]+'? clip\(s\)", s)
        if m:
            job.footage_total, job.footage_done = int(m.group(1)), 0
            job.set_progress("render", 0, f"Downloading footage, 0 of {job.footage_total} clips")
            return
        if re.search(r"Downloading (Pixabay|Pexels) clip", s) and job.footage_total:
            job.footage_done = min(job.footage_done + 1, job.footage_total)
            pct = int(job.footage_done / job.footage_total * 50)
            job.set_progress("render", pct, f"Downloading footage, {job.footage_done} of {job.footage_total} clips")
            return
        sync = [("Transcribing", 35, "Reading the words"), ("Heard ", 55, "Matching words to the Quran"),
                ("Auto-detecting", 65, "Finding the surah"), ("Aligned words", 85, "Matching every word to the audio"),
                ("Listening (wav2vec2", 10, "Listening to the recitation")]
        if job.stage == "sync":
            for key, pct, detail in sync:
                if key in s and pct > job.stage_pct:
                    job.set_progress("sync", pct, detail)
                    return
        if job.stage == "render":
            if "Rendering ayah text" in s:
                job.set_progress("render", 55, "Drawing the ayah text")
            elif "Composing" in s:
                job.set_progress("render", 60, "Drawing the video")

    def _error_from_log(self, job: Job) -> dict:
        text = "\n".join(job.log[-80:]).lower()
        if "re-run with --surah" in text or "ambiguous" in text or "low confidence" in text:
            return {"code": "detection_failed", "message": "Couldn't tell which surah this is."}
        if "no speech recognised" in text:
            return {"code": "no_speech", "message": "No speech was recognised in this clip."}
        return {"code": "unknown", "message": (job.log[-1] if job.log else "The run stopped unexpectedly.")}

    # ── finishing ─────────────────────────────────────────────────
    def _finish_done(self, job: Job, out: Path, done: dict) -> None:
        det = next((e for e in job.events if e["type"] == "detected"), None)
        stem = job.id
        if det:
            name = re.sub(r"[^A-Za-z0-9-]+", "", quran_text.surah_name(int(det["surah"]))[1])
            stem = f"{name}_{det['surah']}_{det['ayah_start']}-{det['ayah_end']}"
        n, final = 1, stem
        while (out.parent / f"{final}.mp4").exists():
            n += 1
            final = f"{stem}_{n}"
        mp4, qa = out.parent / f"{final}.mp4", out.parent / f"{final}.qa.json"
        out.rename(mp4)
        out.with_suffix(".qa.json").rename(qa)
        # keep the request next to the video so "Regenerate With Changes" can prefill from it
        (out.parent / f"{final}.req.json").write_text(json.dumps(job.req, ensure_ascii=False), encoding="utf-8")
        job.final_id = final
        job.state = "done"
        for ev in job.events:
            if ev["type"] == "done":
                ev.update(id=final, mp4=str(mp4), qa_json=str(qa))

    def _finish_failed(self, job: Job) -> None:
        job.state = "failed"
        job.push({"type": "error", **(job.error or {"code": "unknown"})}) if not any(e["type"] == "error" for e in job.events) else None
        cfg = settings_store.load()
        d = Path(cfg["output_dir"]).expanduser()
        d.mkdir(parents=True, exist_ok=True)
        stages = {e["id"]: e["state"] for e in job.events if e["type"] == "stage"}
        rec = {"id": job.id, "title": job.title, "ref": job.ref, "error": job.error, "stages": stages,
               "stage": job.stage, "stage_pct": job.stage_pct, "log": job.log[-400:],
               "started_at": job.started or job.created, "url": job.req.get("url"), "req": job.req}
        (d / f"{job.id}.failed.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")


runner = Runner()
