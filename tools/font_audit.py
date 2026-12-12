#!/usr/bin/env python3
"""
Font audit: does a font cover every codepoint used by the bundled Quran text,
and does it carry the OpenType mark-positioning tables needed to stack marks?

    python tools/font_audit.py [font ...]      (default: the fonts in assets/fonts)
    python tools/font_audit.py --sheet out.png  (Chromium contact sheet of hard cases)

Coverage is exact (cmap). Mark attachment quality still needs eyes: use --sheet.
"""
import argparse
import collections
import os
import sys
import unicodedata
import zlib

from fontTools.ttLib import TTFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from modules import quran_text  # noqa: E402
from modules.browser import launch as browser_launch  # noqa: E402

FONTS = ["assets/fonts/ScheherazadeNew-Regular.ttf"]   # pass other font paths on the command line to compare
EXTRA = "۝٠١٢٣٤٥٦٧٨٩ "  # ayah-end sign, Arabic-Indic digits, space (added by the renderer)


def quran_codepoints():
    counts = collections.Counter()
    for _, _, words in quran_text.iter_ayahs():
        for w in words:
            counts.update(w)
    return counts


def audit(path, counts):
    f = TTFont(os.path.join(ROOT, path))
    cmap = f.getBestCmap()
    need = set(counts) | set(EXTRA)
    missing = sorted(c for c in need if ord(c) not in cmap)
    name = f["name"].getDebugName(1) or os.path.basename(path)
    ver = f["name"].getDebugName(5) or "?"
    lic = (f["name"].getDebugName(13) or "(no licence string)")[:160]
    tables = [t for t in ("GSUB", "GPOS", "GDEF") if t in f]
    feats = set()
    for t in ("GSUB", "GPOS"):
        if t in f and f[t].table.FeatureList:
            feats |= {r.FeatureTag for r in f[t].table.FeatureList.FeatureRecord}
    return name, ver, lic, tables, sorted(feats & {"mark", "mkmk", "ccmp", "liga", "rlig", "calt", "locl", "curs"}), missing


def sheet(out, fonts):
    from playwright.sync_api import sync_playwright
    worst = ["بِسْمِ ٱللَّهِ ٱلرَّحْمَـٰنِ ٱلرَّحِيمِ ۝١",
             "هُدًۭى لِّلْمُتَّقِينَ ۝٢", "وَلَقَدْ يَسَّرْنَا ٱلْقُرْءَانَ ۝١٧",
             "ٱلْعَظِيمِ ۩ ۝٢٦", "وَيَـٰٓأَيُّهَا ٱلَّذِينَ ءَامَنُوا۟ ۝١٠٠",
             "عِوَجَاۜ ۝١", "مَجْرٜىٰهَا وَمُرْسَىٰهَآ ۝٤١", "ٱلسَّمَآءِ ۖ وَٱلْأَرْضِ ۚ ۝٢٨٦"]
    rows = ""
    for fp in fonts:
        import base64
        with open(os.path.join(ROOT, fp), "rb") as fh:
            uri = "data:font/ttf;base64," + base64.b64encode(fh.read()).decode()
        rows += f"<h3 style='font:14px sans-serif'>{os.path.basename(fp)}</h3>"
        rows += f"<style>@font-face{{font-family:F{abs(zlib.crc32(fp.encode()))};src:url('{uri}')}}</style><div style=\"font-family:F{abs(zlib.crc32(fp.encode()))};font-size:54px;direction:rtl;line-height:1.9\">"
        rows += "".join(f"<div>{t}</div>" for t in worst) + "</div>"
    with sync_playwright() as p:
        b = browser_launch(p)
        pg = b.new_page(viewport={"width": 1100, "height": 400})
        pg.set_content(f"<body style='background:#fff;color:#000;margin:20px'>{rows}</body>")
        pg.evaluate("() => document.fonts.ready")
        pg.screenshot(path=out, full_page=True)
        b.close()
    print("wrote", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fonts", nargs="*", default=FONTS)
    ap.add_argument("--sheet")
    a = ap.parse_args()
    counts = quran_codepoints()
    print(f"Quran text uses {len(counts)} distinct codepoints ({sum(counts.values())} total)\n")
    for fp in a.fonts:
        name, ver, lic, tables, feats, missing = audit(fp, counts)
        print(f"{fp}\n  {name} | {ver}\n  tables {tables}; features {feats}\n  licence: {lic}")
        if missing:
            print(f"  MISSING {len(missing)} codepoints:")
            for c in missing:
                print(f"    U+{ord(c):04X} {unicodedata.name(c, '?')}  (used {counts.get(c, 0)}x)")
        else:
            print("  covers every codepoint")
        print()
    if a.sheet:
        sheet(a.sheet, a.fonts)


if __name__ == "__main__":
    main()
