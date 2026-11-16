"""Job history: built from the output folder (a video + its .qa.json), newest first."""
import json
import time
from pathlib import Path

from modules import quran_text


def _title_ref(qa: dict):
    surah = qa.get("surah")
    ayahs = qa.get("ayahs") or []
    if not surah:
        return "Unknown surah", ""
    name = quran_text.surah_name(int(surah))[1]
    if not ayahs:
        return name, ""
    a, b = ayahs[0], ayahs[-1]
    return name, f"{surah}:{a}" + (f"–{b}" if b != a else "")


def job_from_qa(qa_path: Path):
    try:
        qa = json.loads(qa_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    stem = qa_path.name[: -len(".qa.json")]
    mp4 = qa_path.with_name(stem + ".mp4")
    gates, warns = qa.get("gates") or [], qa.get("warnings") or []
    if gates:
        status, text = "block", "Blocked"
    elif warns:
        status, text = "warn", "Ready · 1 warning" if len(warns) == 1 else f"Ready · {len(warns)} warnings"
    else:
        status, text = "ready", "Ready"
    segs = [{"start": r["start_s"], "end": r["end_s"], "repeat": r["repeat"]} for r in qa.get("strip") or []] \
        or qa.get("segments") or []
    title, ref = _title_ref(qa)
    ticks = [{"t": i["t_s"], "kind": "b" if "gate" in i else "w"} for i in [*gates, *warns] if i.get("t_s") is not None]
    st = qa_path.stat()
    return {
        "id": stem,
        "title": title,
        "ref": ref,
        "status": status,
        "text": text,
        "durs": [max(s["end"] - s["start"], 0.1) for s in segs] or None,
        "reps": [n + 1 for n, s in enumerate(segs) if s.get("repeat")],
        "ticks": ticks,
        "prog": None,
        "startedAt": time.strftime("%a %H:%M", time.localtime(st.st_mtime)),
        "size": f"{mp4.stat().st_size / 1e6:.1f} MB" if mp4.exists() else None,
        "duration": f"{qa['audio_seconds']:.1f} s" if qa.get("audio_seconds") else None,
        "_mtime": st.st_mtime,
    }


SHORT = {"disk_full": "Disk full", "bad_url": "Bad link", "private_video": "Video unavailable",
         "no_network": "No network", "detection_failed": "Surah not found", "no_speech": "No speech",
         "unknown": "Stopped"}


def job_from_failed(path: Path):
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    code = (rec.get("error") or {}).get("code", "unknown")
    return {
        "id": rec["id"], "title": rec.get("title") or "New Video", "ref": rec.get("ref") or "",
        "status": "fail", "text": f"Failed · {SHORT.get(code, 'Stopped')}", "durs": None,
        "startedAt": time.strftime("%a %H:%M", time.localtime(rec.get("started_at") or path.stat().st_mtime)),
        "size": None, "duration": None, "_mtime": path.stat().st_mtime,
    }


def scan(output_dir: str) -> list:
    d = Path(output_dir).expanduser()
    if not d.is_dir():
        return []
    jobs = [j for p in d.glob("*.qa.json") if (j := job_from_qa(p))]
    jobs += [j for p in d.glob("*.failed.json") if (j := job_from_failed(p))]
    jobs.sort(key=lambda j: j["_mtime"], reverse=True)
    for j in jobs:
        j.pop("_mtime", None)
    return jobs
