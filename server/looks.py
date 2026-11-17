"""The look choices the UI offers, read from the same config and code the pipeline uses,
so there is one source of truth for moods and text themes."""
from functools import lru_cache

import yaml

from modules.ayah_layer import TEXT_THEMES

from .paths import ROOT

_LABELS = {"nightblue": "Night Blue", "softcontrast": "Soft Contrast"}


def label(key: str) -> str:
    return _LABELS.get(key, key.capitalize())


def key(lbl: str) -> str:
    """UI label -> the pipeline's key ("Night Blue" -> "nightblue")."""
    return lbl.lower().replace(" ", "")


@lru_cache(maxsize=1)
def _config() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8")) or {}


def moods() -> list:
    return [label(k) for k in (_config().get("sourcing", {}).get("moods") or {})]


def text_themes() -> list:
    themes = {**TEXT_THEMES, **(_config().get("render", {}).get("text_themes") or {})}
    base = TEXT_THEMES["classic"]
    out = []
    for k, v in themes.items():
        out.append({"id": k, "label": label(k), "color": v.get("color", base["color"]),
                    "accent": v.get("accent", base["accent"])})
    return out


def bright_moods() -> list:
    return [label(m) for m in (_config().get("sourcing", {}).get("bright_moods") or [])]


def payload() -> dict:
    return {"moods": ["Auto", *moods()], "text_themes": text_themes(), "bright_moods": bright_moods()}
