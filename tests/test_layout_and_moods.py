"""Text layout per aspect, nature-mood choice, Pexels file selection."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.ayah_layer import DEFAULT_TEXT, LANDSCAPE_TEXT, resolve_text
from modules.backgrounds import pick_mood
from modules.sourcing import _covering_file, _pexels_pick_file, _tags_match


def test_resolve_text_portrait_uses_defaults_and_config():
    t = resolve_text({"text": {"color": "#fff"}, "text_landscape": {"max_size": 1}}, "portrait")
    assert t["color"] == "#fff"
    assert t["max_size"] == DEFAULT_TEXT["max_size"]    # landscape overrides ignored
    assert t["zone_width"] == DEFAULT_TEXT["zone_width"]


def test_resolve_text_landscape_merge_order():
    t = resolve_text({"text": {"max_size": 70, "zone_width": 0.5},
                      "text_landscape": {"zone_width": 0.55}}, "landscape")
    assert t["title_y"] == LANDSCAPE_TEXT["title_y"]    # preset over defaults
    assert t["max_size"] == 70                          # render.text over preset
    assert t["zone_width"] == 0.55                      # text_landscape wins


def test_resolve_text_without_config():
    assert resolve_text(None) == DEFAULT_TEXT


def test_pick_mood():
    moods = ["rain", "sky", "ocean"]
    assert pick_mood("sky", moods, 5) == "sky"
    auto = pick_mood("auto", moods, 5)
    assert auto in moods and auto == pick_mood("auto", moods, 5)
    assert pick_mood("auto", [], 5) == "auto"           # no moods configured


FILES = [
    {"link": "p4k", "width": 2160, "height": 3840, "file_type": "video/mp4"},
    {"link": "phd", "width": 1080, "height": 1920, "file_type": "video/mp4"},
    {"link": "psd", "width": 720, "height": 1280, "file_type": "video/mp4"},
    {"link": "lhd", "width": 1920, "height": 1080, "file_type": "video/mp4"},
    {"link": "l4k", "width": 3840, "height": 2160, "file_type": "video/mp4"},
]


def test_pick_file_fit_portrait_takes_lightest_covering():
    assert _pexels_pick_file(FILES, 1080, "portrait", smallest=True) == "phd"


def test_pick_file_fit_landscape_respects_orientation():
    assert _pexels_pick_file(FILES, 1920, "landscape", smallest=True) == "lhd"


def test_pick_file_legacy_largest():
    assert _pexels_pick_file(FILES, 1920) == "l4k"


def test_pick_file_none_when_too_small():
    assert _pexels_pick_file(FILES[2:3], 1080, "portrait", smallest=True) is None


PIXABAY = [
    {"url": "l4k", "width": 3840, "height": 2160, "size": 80},
    {"url": "lqhd", "width": 2560, "height": 1440, "size": 40},
    {"url": "lhd", "width": 1920, "height": 1080, "size": 20},
]


def test_covering_file_landscape_takes_lightest():
    assert _covering_file(PIXABAY, 1920, 1080) == "lhd"


def test_covering_file_portrait_needs_4k_landscape():
    # 1080x1920 cover-crop from 16:9 needs >= 1920 px of height
    assert _covering_file(PIXABAY, 1080, 1920) == "l4k"
    assert _covering_file(PIXABAY[1:], 1080, 1920) is None


def test_covering_file_native_portrait():
    files = PIXABAY + [{"url": "phd", "width": 1080, "height": 1920, "size": 30}]
    assert _covering_file(files, 1080, 1920) == "phd"


def test_tags_match_rejects_off_topic():
    assert _tags_match("rain on window", "rain, water, window, wet")
    assert not _tags_match("rain on window", "cow, ruminant, pasture, meadow")
    assert _tags_match("mountains fog", "mountain, alps, peak")          # plural query
    assert not _tags_match("mountain clouds aerial", "forest, trees, autumn")
