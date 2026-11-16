"""Bundled Quran text: integrity, completeness, and full-ayah display."""

import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules import quran_text
from modules.ayah_layer import _ayah_html, arabic_indic
from modules.quran_align import BASMALA_AYAH, BASMALA_UTHMANI
from modules.renderer import _full_ayah_words, _unique_ayah_words


def test_totals_and_known_counts():
    assert sum(quran_text.ayah_count(n) for n in range(1, 115)) == 6236
    assert quran_text.ayah_count(1) == 7
    assert quran_text.ayah_count(2) == 286
    assert quran_text.ayah_count(112) == 4
    assert quran_text.ayah_count(114) == 6


def test_every_ayah_has_words_and_no_surprise_characters():
    n = 0
    for s, a, words in quran_text.iter_ayahs():
        n += 1
        assert words, (s, a)
        assert all(w.strip() for w in words), (s, a)
    assert n == 6236


def test_surah_names():
    assert quran_text.surah_name(1)[1] == "Al-Fatihah"
    assert quran_text.surah_name(112)[0] == "الإخلاص"


def test_ayah_end_marker_numbering_for_all_ayahs():
    for s, a, words in quran_text.iter_ayahs():
        html = _ayah_html(words, a, True)
        assert html.endswith(f"۝{arabic_indic(a)}</span></span>"), (s, a)
    # the basmala (ayah 0) carries no marker
    assert "۝" not in _ayah_html(BASMALA_UTHMANI.split(), 0, False)


def test_unknown_surah_and_ayah_raise():
    with pytest.raises(quran_text.QuranTextError):
        quran_text.ayah_words(115, 1)
    with pytest.raises(quran_text.QuranTextError):
        quran_text.ayah_words(112, 5)


def test_tampered_data_is_refused(tmp_path, monkeypatch):
    data = tmp_path / "quran-uthmani.json"
    shutil.copy(quran_text.DATA_FILE, data)
    shutil.copy(quran_text.SUMS_FILE, tmp_path / "SHA256SUMS")
    with open(data, "a", encoding="utf-8") as f:
        f.write(" ")
    monkeypatch.setattr(quran_text, "DATA_FILE", str(data))
    monkeypatch.setattr(quran_text, "SUMS_FILE", str(tmp_path / "SHA256SUMS"))
    quran_text._load.cache_clear()
    try:
        with pytest.raises(quran_text.QuranTextError, match="altered"):
            quran_text.ayah_words(1, 1)
    finally:
        monkeypatch.undo()
        quran_text._load.cache_clear()


def _w(ayah, idx):
    return {"ayah_number": ayah, "word_index": idx, "text": f"heard{ayah}_{idx}",
            "start": float(idx), "end": idx + 1.0}


def test_partial_recitation_displays_the_whole_ayah():
    # clip heard only the last two words of 112:4 (5 words) — display all five
    heard = [_w(4, 3), _w(4, 4)]
    shown = _full_ayah_words(heard, 112)
    assert [w["text"] for w in shown[4]] == quran_text.ayah_words(112, 4)
    assert [w["word_index"] for w in shown[4]] == [0, 1, 2, 3, 4]
    # while the heard-only view would have been partial
    assert len(_unique_ayah_words(heard)[4]) == 2


def test_only_recited_ayahs_are_shown_and_basmala_is_full():
    heard = [_w(BASMALA_AYAH, 1), _w(2, 0)]
    shown = _full_ayah_words(heard, 112)
    assert set(shown) == {BASMALA_AYAH, 2}
    assert [w["text"] for w in shown[BASMALA_AYAH]] == BASMALA_UTHMANI.split()


def test_unknown_surah_falls_back_to_heard_words():
    heard = [_w(4, 3)]
    assert _full_ayah_words(heard, None)[4][0]["text"] == "heard4_3"


@pytest.mark.parametrize("args", [(1, 1, 7), (112, 2, 4), (2, 282, 282), (None, None, None)])
def test_valid_ranges(args):
    quran_text.validate_range(*args)


@pytest.mark.parametrize("args", [
    (112, None, None), (None, 1, 4), (112, 1, None),      # partial
    (0, 1, 1), (115, 1, 1),                                # surah out of range
    (112, 0, 4), (112, 5, 5), (112, 3, 2), (112, 1, 5),   # ayah out of range / reversed
])
def test_invalid_ranges(args):
    with pytest.raises(ValueError):
        quran_text.validate_range(*args)
