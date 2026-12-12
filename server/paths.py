"""Where things live. Nothing here reads .env or cookies/."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # the QuranAI repo
# TILAWA_DATA_DIR / TILAWA_OUTPUT_DIR let Docker (or anyone) put settings and videos on a mounted volume.
APP_SUPPORT = Path(os.environ.get("TILAWA_DATA_DIR") or (Path.home() / "Library" / "Application Support" / "Tilawa"))
SETTINGS_FILE = APP_SUPPORT / "settings.json"
DEFAULT_OUTPUT = Path(os.environ.get("TILAWA_OUTPUT_DIR") or (Path.home() / "Movies" / "Tilawa"))
WEB_DIST = ROOT / "web" / "dist"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def hf_cache() -> Path:
    base = os.environ.get("HF_HUB_CACHE") or os.environ.get("HUGGINGFACE_HUB_CACHE")
    if base:
        return Path(base)
    return Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
