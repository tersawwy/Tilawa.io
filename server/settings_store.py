"""App settings, stored only on this Mac (owner-readable file).

API keys are write-only from the browser's point of view: reads return a mask
(last four characters). They are handed to the pipeline as environment
variables when a job starts. The repo's .env is never read or shown here."""
import json
import os
from copy import deepcopy

from . import looks
from .paths import APP_SUPPORT, DEFAULT_OUTPUT, SETTINGS_FILE

DEFAULTS = {
    "output_dir": str(DEFAULT_OUTPUT),
    "look": {"style": "Mushaf", "aspect": "Portrait", "background": "Nature footage", "mood": "Auto", "text_theme": "Classic"},
    "tiktok_enabled": False,
    "keys": {"footage_pixabay": "", "footage_pexels": ""},
    "accepted_notice": False,
}
LOOK_CHOICES = {
    "style": {"Mushaf", "Word-pop"},
    "aspect": {"Portrait", "Landscape"},
    "background": {"Nature footage", "Source video, blurred"},
    "mood": {"Auto", *looks.moods()},                       # from config.yaml sourcing.moods
    "text_theme": {t["label"] for t in looks.text_themes()},  # from ayah_layer.TEXT_THEMES (+ config)
}


def _merge(base: dict, extra: dict) -> dict:
    out = deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        elif k in out:
            out[k] = v
    return out


def load() -> dict:
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            return _merge(DEFAULTS, json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        return deepcopy(DEFAULTS)


def _save(data: dict) -> None:
    APP_SUPPORT.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, SETTINGS_FILE)


def mask(key: str) -> str:
    return "" if not key else "•" * 12 + key[-4:]


def public(data: dict) -> dict:
    """What the browser may see: no raw keys."""
    out = deepcopy(data)
    out["keys"] = {k: mask(v) for k, v in data["keys"].items()}
    out.pop("accepted_notice", None)
    return out


def update(patch: dict) -> dict:
    data = load()
    if "output_dir" in patch and isinstance(patch["output_dir"], str) and patch["output_dir"].strip():
        data["output_dir"] = os.path.expanduser(patch["output_dir"].strip())
    for k, allowed in LOOK_CHOICES.items():
        v = (patch.get("look") or {}).get(k)
        if v in allowed:
            data["look"][k] = v
    if isinstance(patch.get("tiktok_enabled"), bool):
        data["tiktok_enabled"] = patch["tiktok_enabled"]
    for k, v in (patch.get("keys") or {}).items():
        # a value still showing the mask means "unchanged"
        if k in data["keys"] and isinstance(v, str) and not v.startswith("•"):
            data["keys"][k] = v.strip()
    _save(data)
    return data


def accept_notice() -> None:
    data = load()
    data["accepted_notice"] = True
    _save(data)


def key_env(data: dict) -> dict:
    """Environment variables for a pipeline run (only keys that were set)."""
    env = {}
    if data["keys"]["footage_pixabay"]:
        env["PIXABAY_API_KEY"] = data["keys"]["footage_pixabay"]
    if data["keys"]["footage_pexels"]:
        env["PEXELS_API_KEY"] = data["keys"]["footage_pexels"]
    return env
