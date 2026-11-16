#!/usr/bin/env python3
"""
Build the bundled Quran text from two independent sources and audit them.

  primary   Quran.com API v4, per-word `text_uthmani` (what the renderer shows)
  secondary Tanzil Uthmani text (independent check)

Outputs (all under assets/quran/ unless noted):
  quran-uthmani.json   {"surahs": {"1": {"name_ar", "name_en", "ayahs": {"1": ["word", ...]}}}}
  SHA256SUMS           checksum of quran-uthmani.json
  docs/text-audit.md   every primary-vs-secondary difference, grouped by codepoint class

Usage:
    python tools/build_quran_data.py            # build from network, write files
    python tools/build_quran_data.py --verify   # check bundled file against SHA256SUMS
                                                # (offline), then re-diff against Tanzil
                                                # if --online is also given

Only NFC is applied before comparing; nothing else is normalised, so any
encoding-convention difference between the sources shows up in the audit.
"""

import argparse
import hashlib
import json
import os
import sys
import time
import unicodedata
from collections import Counter, defaultdict

import requests

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA_DIR = os.path.join(ROOT, "assets", "quran")
DATA_FILE = os.path.join(DATA_DIR, "quran-uthmani.json")
SUMS_FILE = os.path.join(DATA_DIR, "SHA256SUMS")
AUDIT_FILE = os.path.join(ROOT, "docs", "text-audit.md")

QURANCOM = "https://api.quran.com/api/v4"
TANZIL = ("https://tanzil.net/pub/download/index.php?marks=true&sajdah=false"
          "&tatweel=false&quranType=uthmani&outType=txt-2&agree=true")

TOTAL_AYAHS = 6236
TOTAL_SURAHS = 114


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _get(url: str, **kw):
    last = None
    for attempt in range(5):
        try:
            r = requests.get(url, timeout=30, headers={"Accept": "application/json"}, **kw)
            r.raise_for_status()
            return r
        except Exception as e:  # network flake: back off and retry
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed after retries: {last}")


def fetch_primary() -> dict:
    chapters = _get(f"{QURANCOM}/chapters").json()["chapters"]
    surahs = {}
    for ch in chapters:
        n = ch["id"]
        ayahs = {}
        page = 1
        while True:
            data = _get(
                f"{QURANCOM}/verses/by_chapter/{n}",
                params={"words": "true", "word_fields": "text_uthmani",
                        "per_page": 50, "page": page},
            ).json()
            for v in data["verses"]:
                ayah = int(v["verse_key"].split(":")[1])
                words = [
                    unicodedata.normalize("NFC", w["text_uthmani"])
                    for w in v["words"] if w.get("char_type_name") == "word"
                ]
                ayahs[str(ayah)] = words
            nxt = data["pagination"].get("next_page")
            if not nxt:
                break
            page = nxt
        assert len(ayahs) == ch["verses_count"], (n, len(ayahs), ch["verses_count"])
        surahs[str(n)] = {
            "name_ar": ch["name_arabic"],
            "name_en": ch["name_simple"],
            "ayahs": ayahs,
        }
        print(f"  primary: surah {n:3d}  {len(ayahs)} ayahs", flush=True)
    return surahs


def fetch_tanzil() -> dict:
    """{(surah, ayah): text}. Tanzil txt-2 lines are `surah|ayah|text`."""
    raw = _get(TANZIL).content.decode("utf-8-sig")
    out = {}
    for line in raw.splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("|", 2)
        if len(parts) != 3:
            continue
        out[(int(parts[0]), int(parts[1]))] = unicodedata.normalize("NFC", parts[2].strip())
    return out


def structural_checks(surahs: dict) -> list:
    problems = []
    if len(surahs) != TOTAL_SURAHS:
        problems.append(f"surah count {len(surahs)} != {TOTAL_SURAHS}")
    total = sum(len(s["ayahs"]) for s in surahs.values())
    if total != TOTAL_AYAHS:
        problems.append(f"ayah count {total} != {TOTAL_AYAHS}")
    for n, s in surahs.items():
        nums = sorted(int(a) for a in s["ayahs"])
        if nums != list(range(1, len(nums) + 1)):
            problems.append(f"surah {n}: ayah numbering has gaps")
        for a, words in s["ayahs"].items():
            if not words or any(not w.strip() for w in words):
                problems.append(f"{n}:{a}: empty ayah or empty word")
    return problems


def cp_name(ch: str) -> str:
    return f"U+{ord(ch):04X} {unicodedata.name(ch, '?')}"


def diff_char_classes(a: str, b: str):
    """Codepoint-level diff via difflib; returns list of (op, a_seg, b_seg)."""
    import difflib
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return [(op, a[i1:i2], b[j1:j2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal"]


BASMALA = "بِسْمِ ٱللَّهِ ٱلرَّحْمَـٰنِ ٱلرَّحِيمِ "
# Marks Quran.com adds that Tanzil's Uthmani text does not carry (a documented
# encoding convention, not a different reading): iqlab/idgham small meem marks
# and the hizb-start sign.
CONVENTION_MARKS = {"\u06ED", "\u06E2", "\u06DE"}


def _reduce(text: str) -> str:
    """Strip only the known convention marks and collapse whitespace."""
    t = "".join(c for c in text if c not in CONVENTION_MARKS)
    t = " ".join(t.split())
    # Tanzil sometimes separates a pause mark by a space, Quran.com does not
    # (or vice versa): a space directly before U+06D6..U+06DC carries no meaning.
    return "".join(c for i, c in enumerate(t)
                   if not (c == " " and i + 1 < len(t) and "\u06D6" <= t[i + 1] <= "\u06DC"))


def _strip_tanzil_basmala(key, text: str) -> str:
    n, a = key
    if a == 1 and n not in (1, 9):
        pref = unicodedata.normalize("NFC", BASMALA)
        if text.startswith(pref):
            return text[len(pref):]
        # alternative spelling of the same basmala (shadda order)
        words = text.split(" ")
        if len(words) > 4 and "\u0633\u0652\u0645" in words[0]:  # سْم
            return " ".join(words[4:])
    return text


def token_problems(surahs: dict) -> list:
    """Whitespace inside a word token, empty tokens, or invisible bidi marks in
    the primary source. Each would show up as a visible/typographic defect."""
    bad = []
    for n, s in surahs.items():
        for a, words in s["ayahs"].items():
            for i, w in enumerate(words):
                flags = []
                # Quran.com conventions that are not defects: a leading hizb sign
                # ("۞ word") and pause marks attached after a space ("word ۚ ۗ").
                core = w
                if core.startswith("\u06DE "):
                    core = core[2:]
                parts = core.split(" ")
                while len(parts) > 1 and len(parts[-1]) == 1 and "\u06D6" <= parts[-1] <= "\u06ED":
                    parts.pop()
                core = " ".join(parts)
                if core != core.strip() or "  " in core:
                    flags.append("leading/trailing/double whitespace")
                elif " " in core:
                    flags.append("multi-word token")
                if not w.strip():
                    flags.append("empty token")
                if any(c in w for c in "\u200e\u200f\u200b\u200c\u200d\u202a\u202b\u202c\ufeff"):
                    flags.append("invisible format char")
                if flags:
                    bad.append((int(n), int(a), i, repr(w), "; ".join(flags)))
    return bad


def audit(surahs: dict, tanzil: dict) -> str:
    identical = 0
    diffs = []  # (key, primary, secondary)
    missing = []
    for n, s in surahs.items():
        for a, words in s["ayahs"].items():
            key = (int(n), int(a))
            prim = " ".join(words)
            sec = tanzil.get(key)
            if sec is None:
                missing.append(key)
            elif sec == prim:
                identical += 1
            else:
                diffs.append((key, prim, sec))

    classes = defaultdict(list)  # description -> [keys]
    for key, prim, sec in diffs:
        for op, pa, sb in diff_char_classes(prim, sec):
            pa_s = ", ".join(cp_name(c) for c in pa) or "(none)"
            sb_s = ", ".join(cp_name(c) for c in sb) or "(none)"
            classes[f"{op}: Quran.com [{pa_s}] vs Tanzil [{sb_s}]"].append(key)

    # Unexplained = differences left after removing the known conventions.
    unexplained = []
    for key, prim, sec in diffs:
        sec_nb = _strip_tanzil_basmala(key, sec)
        if _reduce(prim) != _reduce(sec_nb):
            unexplained.append((key, prim, sec_nb))
    tok_bad = token_problems(surahs)

    lines = [
        "# Quran text audit",
        "",
        "Generated by `tools/build_quran_data.py`. Do not edit by hand.",
        "",
        "Primary: Quran.com API v4 per-word `text_uthmani` (joined with single spaces).",
        "Secondary: Tanzil Uthmani text (`marks=true, sajdah=false, tatweel=false`).",
        "Only NFC was applied before comparing.",
        "",
        f"- Ayahs in primary: {sum(len(s['ayahs']) for s in surahs.values())}",
        f"- Ayahs in Tanzil: {len(tanzil)}",
        f"- Missing from Tanzil: {len(missing)}",
        f"- Identical after NFC: {identical}",
        f"- Different: {len(diffs)}",
        f"- Different after removing known conventions (below): {len(unexplained)}",
        f"- Word tokens with whitespace / empty / invisible chars: {len(tok_bad)}",
        "",
        "Known conventions removed before the second comparison: Quran.com adds",
        "U+06ED and U+06E2 (small meem marks on tanween) and U+06DE (hizb sign),",
        "which Tanzil omits; Tanzil prepends the basmala to ayah 1 of every surah",
        "except 1 and 9; whitespace is collapsed. These are encoding conventions, not",
        "different wording.",
        "",
        "## Unexplained differences (need review by someone who reads Quranic Arabic)",
        "",
    ] + ([f"- {k[0]}:{k[1]}\n  - Quran.com: `{p}`\n  - Tanzil:    `{t}`" for k, p, t in unexplained] or ["None."]) + [
        "",
        "## Defective word tokens in the primary source",
        "",
    ] + ([f"- {n}:{a} word {i}: {w} ({f})" for n, a, i, w, f in tok_bad] or ["None."]) + [
        "",
        "## Differences by character class (all, before removing conventions)",
        "",
    ]
    if not classes:
        lines.append("None.")
    else:
        lines.append("| Count | Difference | First ayahs |")
        lines.append("|---|---|---|")
        for desc, keys in sorted(classes.items(), key=lambda kv: -len(kv[1])):
            sample = ", ".join(f"{s}:{a}" for s, a in keys[:5])
            lines.append(f"| {len(keys)} | {desc} | {sample} |")
    lines += ["", "## Ayahs with differences", ""]
    if not diffs:
        lines.append("None.")
    else:
        for (n, a), _, _ in diffs:
            lines.append(f"- {n}:{a}")
    return "\n".join(lines) + "\n"


def write_outputs(surahs: dict, report: str):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump({"source": "Quran.com API v4 text_uthmani", "surahs": surahs},
                  f, ensure_ascii=False, indent=0, sort_keys=False)
        f.write("\n")
    with open(SUMS_FILE, "w", encoding="utf-8") as f:
        f.write(f"{sha256(DATA_FILE)}  quran-uthmani.json\n")
    os.makedirs(os.path.dirname(AUDIT_FILE), exist_ok=True)
    with open(AUDIT_FILE, "w", encoding="utf-8") as f:
        f.write(report)


def verify_local() -> bool:
    if not (os.path.exists(DATA_FILE) and os.path.exists(SUMS_FILE)):
        print("FAIL: bundled data or SHA256SUMS missing")
        return False
    want = open(SUMS_FILE, encoding="utf-8").read().split()[0]
    got = sha256(DATA_FILE)
    if want != got:
        print(f"FAIL: checksum mismatch\n  expected {want}\n  actual   {got}")
        return False
    with open(DATA_FILE, encoding="utf-8") as f:
        surahs = json.load(f)["surahs"]
    problems = structural_checks(surahs)
    for p in problems[:20]:
        print("FAIL:", p)
    if problems:
        return False
    print(f"OK: checksum matches, {TOTAL_SURAHS} surahs, {TOTAL_AYAHS} ayahs")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verify", action="store_true", help="verify bundled data (offline)")
    ap.add_argument("--online", action="store_true", help="with --verify: also re-diff against Tanzil")
    args = ap.parse_args()

    if args.verify:
        ok = verify_local()
        if ok and args.online:
            with open(DATA_FILE, encoding="utf-8") as f:
                surahs = json.load(f)["surahs"]
            report = audit(surahs, fetch_tanzil())
            print(report.split("## Differences")[0])
        return 0 if ok else 1

    print("Fetching primary (Quran.com)...")
    surahs = fetch_primary()
    problems = structural_checks(surahs)
    if problems:
        for p in problems[:20]:
            print("FAIL:", p)
        return 1
    print("Fetching secondary (Tanzil)...")
    tanzil = fetch_tanzil()
    report = audit(surahs, tanzil)
    write_outputs(surahs, report)
    print(report.split("## Ayahs with differences")[0])
    print(f"Wrote {DATA_FILE}\n      {SUMS_FILE}\n      {AUDIT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
