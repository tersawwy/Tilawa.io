"""Text read back from Chromium's DOM equals the bundled text, codepoint for
codepoint, for every ayah (so no CSS / bidi / shaping step alters it)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules import quran_text
from modules.browser import launch as browser_launch
from modules.ayah_layer import _ayah_html, _template, arabic_indic, DEFAULT_TEXT

FONT = os.path.join(os.path.dirname(__file__), "..", "assets", "fonts", "ScheherazadeNew-Regular.ttf")


def test_dom_roundtrip_all_ayahs():
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    cases = []
    for s, a, words in quran_text.iter_ayahs():
        cases.append((f"{s}:{a}", _ayah_html(words, a, True), " ".join(words) + f" ۝{arabic_indic(a)}"))
    with sync_playwright() as p:
        try:
            browser = browser_launch(p)
        except Exception as e:  # Chromium not installed
            pytest.skip(f"Chromium unavailable: {e}")
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.set_content(_template(FONT, DEFAULT_TEXT, 1080))
        bad = page.evaluate(
            """(cases) => cases.filter(([k, html, want]) => {
                 const el = document.getElementById('ayah'); el.innerHTML = html;
                 return el.textContent !== want; }).map(c => c[0])""",
            cases,
        )
        browser.close()
    assert bad == [], f"{len(bad)} ayahs differ after DOM round trip, e.g. {bad[:5]}"
