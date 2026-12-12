"""Plain-language messages for the failures users actually hit.

`classify` maps an exception to a small code; `message` turns the code into one
line telling the user what to do. The raw stack trace is only printed with
--verbose (or TILAWA_VERBOSE=1), and always when the web app drives a run
(its log view keeps the detail).
"""

import shutil


class UserError(Exception):
    """A problem the user can fix; shown as one line, no stack trace."""


def classify(exc: BaseException) -> dict:
    text = f"{type(exc).__name__}: {exc}".lower()
    if isinstance(exc, FileNotFoundError) and "ffmpeg" in text or "ffmpeg not found" in text \
            or "no such file or directory: 'ffmpeg'" in text or "no such file or directory: 'ffprobe'" in text:
        return {"code": "ffmpeg_missing"}
    if isinstance(exc, OSError) and getattr(exc, "errno", None) == 28 or "no space left" in text:
        return {"code": "disk_full", "free_bytes": shutil.disk_usage(".").free, "need_bytes": None}
    if "private video" in text or "sign in" in text or "not available in your country" in text \
            or "video unavailable" in text or "this video is" in text or "age-restricted" in text:
        return {"code": "private_video"}
    if "unsupported url" in text or "is not a valid url" in text or "invalid url" in text:
        return {"code": "bad_url"}
    if any(k in text for k in ("name resolution", "connection", "network is unreachable", "timed out", "max retries")):
        return {"code": "no_network"}
    if "out of memory" in text or isinstance(exc, MemoryError):
        return {"code": "out_of_memory"}
    if "executable doesn't exist" in text or "playwright install" in text:
        return {"code": "chromium_missing"}
    return {"code": "unknown"}


_MESSAGES = {
    "ffmpeg_missing": "ffmpeg was not found. Install it (macOS: brew install ffmpeg) and try again.",
    "disk_full": "The disk is full. Free some space (videos and cached footage live in output/ and cache/) and try again.",
    "private_video": "That video can't be downloaded: it is private, age-restricted, removed or blocked in your region. Try another link.",
    "bad_url": "That doesn't look like a video link yt-dlp can read. Paste the full YouTube URL.",
    "no_network": "Network problem: couldn't reach the server. Check your connection and try again. "
                  "(If yt-dlp is old, update it: pip install -U yt-dlp.)",
    "out_of_memory": "Ran out of memory. Close other apps, or use a shorter --duration.",
    "chromium_missing": "Chromium is missing. Run: python -m playwright install chromium",
}


def message(exc: BaseException, info: dict) -> str:
    """One line for the terminal."""
    if isinstance(exc, UserError):
        return str(exc)
    return _MESSAGES.get(info.get("code", "unknown")) or f"Something went wrong: {str(exc)[:300]} (re-run with --verbose for details)"
