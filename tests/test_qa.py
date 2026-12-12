"""QA report and upload gating."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules import quran_text
from modules.qa import build_report, format_summary

META = {"surah": 112, "start_ayah": 1, "end_ayah": 4, "manual": False, "dropped_tail": 0,
        "detection": {"score": 0.8, "runner_up_surah": 55, "runner_up_score": 0.3, "margin": 0.5}}


def ayah(a, t0, seg=0, conf=-0.5, n=None, timing=None):
    total = len(quran_text.ayah_words(112, a))
    out = []
    for i in range(n or total):
        w = {"ayah_number": a, "word_index": i, "start": t0 + i * 0.5, "end": t0 + i * 0.5 + 0.45,
             "segment_id": seg, "confidence": conf, "text": "x"}
        if timing:
            w["timing"] = timing
        out.append(w)
    return out


def clean():
    return ayah(1, 0) + ayah(2, 3) + ayah(3, 6) + ayah(4, 9)


def test_clean_run_is_allowed():
    r = build_report(clean(), META)
    assert r["upload_allowed"] and not r["gates"] and not r["warnings"]
    assert r["ayahs"] == [1, 2, 3, 4] and r["repeats"] == 0 and r["words"] == 15
    assert r["confidence"]["min"] == -0.5


def test_no_words_blocks():
    r = build_report([], META)
    assert not r["upload_allowed"] and r["gates"][0]["gate"] == "no_words"


def test_heard_timing_fallback_blocks():
    words = ayah(1, 0, timing="heard") + ayah(2, 3)
    r = build_report(words, META)
    assert [g["gate"] for g in r["gates"]] == ["heard_timing_fallback"]
    assert r["heard_timing_words"] == len(ayah(1, 0))


def test_low_confidence_blocks():
    r = build_report(ayah(1, 0, conf=-2.4) + ayah(2, 3), META)
    assert "low_confidence" in [g["gate"] for g in r["gates"]]


def test_repeat_is_counted_not_blocked():
    words = ayah(1, 0, seg=0) + ayah(1, 5, seg=1) + ayah(2, 9, seg=1)
    r = build_report(words, META)
    assert r["repeats"] == 1 and r["upload_allowed"]


def test_interior_partial_ayah_warns():
    words = ayah(1, 0) + ayah(2, 3, n=1) + ayah(3, 6) + ayah(4, 9)
    r = build_report(words, META)
    assert [w["warning"] for w in r["warnings"]] == ["partial_ayah"]
    assert r["upload_allowed"]


def test_edge_ayahs_may_be_partial():
    words = ayah(1, 0, n=1) + ayah(2, 3) + ayah(3, 6) + ayah(4, 9, n=3)
    r = build_report(words, META)
    assert not r["warnings"]


def test_tail_fragment_warns():
    # the J-sajdah pattern: one first word of the next ayah in the last second
    words = ayah(1, 0) + ayah(2, 3) + ayah(3, 6) + ayah(4, 9, n=1)
    words[-1]["end"] = words[-1]["start"] + 1.1
    r = build_report(words, META)
    assert "tail_ayah_fragment" in [w["warning"] for w in r["warnings"]]


def test_riwaya_suspect_blocks():
    r = build_report(clean(), META, riwaya={"suspect": True, "message": "Warsh?"})
    assert not r["upload_allowed"] and r["gates"][0]["gate"] == "riwaya_suspect"


def test_narrow_margin_warns():
    meta = {**META, "detection": {**META["detection"], "margin": 0.08}}
    r = build_report(clean(), meta)
    assert "narrow_detection_margin" in [w["warning"] for w in r["warnings"]]


def test_summary_mentions_refusal():
    text = format_summary(build_report([], META))
    assert "REFUSED" in text and "no_words" in text
    assert "Upload: allowed" in format_summary(build_report(clean(), META))


def test_strip_has_one_entry_per_ayah_run_and_marks_repeats():
    words = ayah(1, 0, seg=0) + ayah(2, 3, seg=0) + ayah(2, 8, seg=1) + ayah(3, 12, seg=1)
    strip = build_report(words, META)["strip"]
    assert [(s["ref"], s["repeat"]) for s in strip] == [
        ("112:1", False), ("112:2", False), ("112:2", True), ("112:3", False)]
    assert all(s["end_s"] > s["start_s"] for s in strip)


def test_issues_carry_a_timestamp():
    words = ayah(1, 0) + ayah(2, 3, n=1) + ayah(3, 6) + ayah(4, 9)
    r = build_report(words, META)
    assert r["warnings"][0]["t_s"] == 3.0                      # partial ayah 2 starts at 3.0
    r = build_report(ayah(1, 0, timing="heard") + ayah(2, 3), META)
    assert r["gates"][0]["t_s"] == 0.0


def test_report_states_its_scope_and_summary_prints_it():
    from modules.qa import format_summary
    r = build_report(clean(), META)
    assert "Hafs" in r["scope"] and "NOT detected" in r["scope"]
    assert "Scope:" in format_summary(r)
