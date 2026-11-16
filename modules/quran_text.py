"""
Bundled Quran text (Uthmani, per word) with checksum verification.

The text lives in assets/quran/quran-uthmani.json and is built/audited by
tools/build_quran_data.py. Nothing here touches the network. The file's SHA-256
is checked against assets/quran/SHA256SUMS the first time it is loaded in a
process; a mismatch raises QuranTextError instead of rendering altered text.
"""

import hashlib
import json
import os
from functools import lru_cache
from typing import List, Tuple

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "quran")
DATA_FILE = os.path.join(_DIR, "quran-uthmani.json")
SUMS_FILE = os.path.join(_DIR, "SHA256SUMS")

SURAH_COUNT = 114
AYAH_COUNT = 6236


class QuranTextError(RuntimeError):
    """The bundled Quran text is missing, altered, or malformed."""


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def checksum() -> str:
    """SHA-256 of the bundled text file (the value recorded in QA reports)."""
    return _sha256(DATA_FILE)


@lru_cache(maxsize=1)
def _load() -> dict:
    for path in (DATA_FILE, SUMS_FILE):
        if not os.path.exists(path):
            raise QuranTextError(
                f"Missing {os.path.relpath(path)}. Run: python tools/build_quran_data.py"
            )
    with open(SUMS_FILE, encoding="utf-8") as f:
        expected = f.read().split()[0]
    actual = _sha256(DATA_FILE)
    if expected != actual:
        raise QuranTextError(
            "assets/quran/quran-uthmani.json does not match SHA256SUMS "
            f"(expected {expected[:12]}…, got {actual[:12]}…). Refusing to use altered Quran text."
        )
    with open(DATA_FILE, encoding="utf-8") as f:
        surahs = json.load(f)["surahs"]
    n_ayahs = sum(len(s["ayahs"]) for s in surahs.values())
    if len(surahs) != SURAH_COUNT or n_ayahs != AYAH_COUNT:
        raise QuranTextError(f"Bundled text has {len(surahs)} surahs / {n_ayahs} ayahs, "
                             f"expected {SURAH_COUNT} / {AYAH_COUNT}.")
    return surahs


def _surah(surah: int) -> dict:
    try:
        return _load()[str(surah)]
    except KeyError:
        raise QuranTextError(f"No such surah: {surah} (valid: 1-{SURAH_COUNT})") from None


def ayah_count(surah: int) -> int:
    return len(_surah(surah)["ayahs"])


def ayah_words(surah: int, ayah: int) -> List[str]:
    """Per-word Uthmani text of one ayah, exactly as bundled."""
    try:
        return list(_surah(surah)["ayahs"][str(ayah)])
    except KeyError:
        raise QuranTextError(
            f"No such ayah: {surah}:{ayah} (surah {surah} has {ayah_count(surah)} ayahs)"
        ) from None


def ayah_text(surah: int, ayah: int) -> str:
    return " ".join(ayah_words(surah, ayah))


def surah_name(surah: int) -> Tuple[str, str]:
    """(arabic_name, english_name)."""
    s = _surah(surah)
    return s["name_ar"], s["name_en"]


def iter_ayahs():
    """Yield (surah, ayah, words) for the whole Quran in order."""
    surahs = _load()
    for n in range(1, SURAH_COUNT + 1):
        ayahs = surahs[str(n)]["ayahs"]
        for a in range(1, len(ayahs) + 1):
            yield n, a, ayahs[str(a)]


def validate_range(surah, start_ayah, end_ayah) -> None:
    """Check the manual --surah/--start-ayah/--end-ayah override.

    All three or none; surah 1-114; 1 <= start <= end <= surah length.
    Raises ValueError with a one-line message for the user."""
    given = [v is not None for v in (surah, start_ayah, end_ayah)]
    if not any(given):
        return
    if not all(given):
        raise ValueError("--surah, --start-ayah and --end-ayah must be given together "
                         "(or none of them, to auto-detect).")
    if not 1 <= surah <= SURAH_COUNT:
        raise ValueError(f"--surah must be 1-{SURAH_COUNT}, got {surah}.")
    n = ayah_count(surah)
    if not 1 <= start_ayah <= n:
        raise ValueError(f"--start-ayah must be 1-{n} for surah {surah}, got {start_ayah}.")
    if not start_ayah <= end_ayah <= n:
        raise ValueError(f"--end-ayah must be {start_ayah}-{n} for surah {surah}, got {end_ayah}.")
