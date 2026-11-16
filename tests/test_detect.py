"""Surah detection: score, runner-up and margin."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules import quran_text
from modules.sync import detect_ayahs, rank_surahs


def text(s, a, b):
    return " ".join(quran_text.ayah_text(s, i) for i in range(a, b + 1))


def test_exact_text_is_found_with_margin():
    r = detect_ayahs(text(112, 1, 4))
    assert tuple(r) == (112, 1, 4)
    assert r.score > 0.9 and r.margin > 0.3
    assert r.runner_up_surah != 112


def test_ranking_has_one_entry_per_surah_best_first():
    ranked = rank_surahs(text(97, 1, 5))
    assert len(ranked) == 114
    assert ranked[0][1] == 97
    assert [r[0] for r in ranked] == sorted((r[0] for r in ranked), reverse=True)


def test_ambiguous_match_stops():
    # an impossible margin requirement simulates two near-identical passages
    with pytest.raises(SystemExit):
        detect_ayahs(text(112, 1, 4), min_margin=1.5)


def test_non_quran_text_stops():
    with pytest.raises(SystemExit):
        detect_ayahs("hello world this is not arabic")


def test_empty_stops():
    with pytest.raises(SystemExit):
        detect_ayahs("")
