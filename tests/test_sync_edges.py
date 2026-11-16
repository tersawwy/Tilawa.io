"""Tail-fragment drop and leading-edge snap."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.sync import _drop_tail_fragment, _snap_leading_edge


def w(a, i, s, e):
    return {"ayah_number": a, "word_index": i, "start": s, "end": e, "text": "x"}


def ayah17_then_18(n18=1, gap=0.12, dur=1.12):
    base = [w(17, i, 60 + i * 0.5, 60.45 + i * 0.5) for i in range(13)]
    end = base[-1]["end"]
    tail = [w(18, i, end + gap + i * dur / n18, end + gap + (i + 1) * dur / n18) for i in range(n18)]
    return base + tail


def test_held_vowel_fragment_is_dropped():
    words = ayah17_then_18()
    out = _drop_tail_fragment(words, 32)
    assert out == words[:-1]


def test_real_next_ayah_start_is_kept():
    words = ayah17_then_18(n18=3, dur=3.0)           # 3 words, 3 s: really recited
    assert _drop_tail_fragment(words, 32) == words


def test_fragment_after_a_pause_is_kept():
    words = ayah17_then_18(gap=2.0)
    assert _drop_tail_fragment(words, 32) == words


def test_single_ayah_is_untouched():
    words = [w(112, i, i, i + 0.9) for i in range(4)]
    assert _drop_tail_fragment(words, 112) == words


def test_snap_moves_first_word_to_onset():
    words = [w(282, 0, 2.04, 2.7), w(282, 1, 2.8, 3.4)]
    out, moved = _snap_leading_edge(words, [(0.16, 7.5)], ctc_starts=[2.04, 2.8])
    assert out[0]["start"] == 0.16 and out[0]["start_snapped"] and moved == 1.88
    assert out[1] == words[1] and words[0]["start"] == 2.04   # input not mutated


def test_snap_skipped_when_something_was_heard_in_the_gap():
    words = [w(2, 0, 2.04, 2.7)]
    assert _snap_leading_edge(words, [(0.16, 7.5)], ctc_starts=[0.9, 2.04])[1] == 0.0


def test_snap_skipped_without_ctc_words_or_small_gap_or_huge_gap():
    words = [w(2, 0, 2.04, 2.7)]
    assert _snap_leading_edge(words, [(0.16, 7.5)], ctc_starts=[])[1] == 0.0
    assert _snap_leading_edge(words, [(1.8, 7.5)], ctc_starts=[2.04])[1] == 0.0
    assert _snap_leading_edge(words, [(0.0, 7.5)], ctc_starts=[2.04], max_snap=1.0)[1] == 0.0


def test_snap_uses_the_words_own_opening_fragment():
    # I-long: CTC heard "يا" at 0.24 s, the next fragment at 2.12 s; aligned start 2.04 s
    words = [w(282, 0, 2.04, 2.72), w(282, 1, 2.76, 3.46)]
    out, moved = _snap_leading_edge(words, [(0.16, 7.5)], ctc_starts=[0.24, 2.12, 2.94])
    assert out[0]["start"] == 0.24 and moved == 1.8


def test_snap_skipped_for_talk_before_the_recitation():
    words = [w(2, 0, 6.0, 6.7)]
    assert _snap_leading_edge(words, [(0.16, 9.0)], ctc_starts=[0.2, 1.0, 2.0, 3.0, 6.0])[1] == 0.0
    assert _snap_leading_edge(words, [(0.16, 9.0)], ctc_starts=[1.5, 6.0])[1] == 0.0   # starts 1.3 s after onset
