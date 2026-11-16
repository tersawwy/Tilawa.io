"""Structured progress for front-ends.

When TILAWA_EVENTS=1 is set, emit() prints one line per event:
    TILAWA_EVENT {"type": "...", ...}
Otherwise it does nothing, so the command line behaves exactly as before."""
import json
import os
import sys


def enabled() -> bool:
    return os.environ.get("TILAWA_EVENTS") == "1"


def emit(type_: str, **data) -> None:
    if not enabled():
        return
    sys.stdout.write("TILAWA_EVENT " + json.dumps({"type": type_, **data}, ensure_ascii=False) + "\n")
    sys.stdout.flush()
