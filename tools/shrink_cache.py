#!/usr/bin/env python3
"""Shrink the nature-footage cache (cache/nature) in place.

Old downloads are often 4K, 30-60 s and 300-400 MB each; a 1080-wide video uses a small part of that.
Each clip is scaled down to still cover its frame (portrait 1080x1920, landscape 1920x1080), cut to 40 s
and stripped of audio. The clips are only a cache: anything you don't like re-downloads on demand.

    python tools/shrink_cache.py --dry-run     # show what would shrink, change nothing
    python tools/shrink_cache.py               # do it
    python tools/shrink_cache.py --limit-gb 2  # then also delete least-recently-used clips above 2 GB
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from modules.sourcing import _probe_clip, prune_cache, shrink_clip  # noqa: E402

FRAMES = {"portrait": (1080, 1920), "landscape": (1920, 1080)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit-gb", type=float, default=None, help="afterwards, delete oldest clips above this size")
    ap.add_argument("--root", default="cache/nature")
    a = ap.parse_args()

    root = Path(a.root)
    clips = sorted(p for p in root.rglob("*.mp4") if p.is_file())
    before = sum(p.stat().st_size for p in clips)
    print(f"{len(clips)} clip(s), {before / 1e9:.2f} GB in {root}")
    changed = 0
    for p in clips:
        orient = "landscape" if "landscape" in p.parts else "portrait"
        W, H = FRAMES[orient]
        info = _probe_clip(str(p))
        if not info:
            print(f"  skip (unreadable) {p}")
            continue
        if a.dry_run:
            heavy = info["size"] / max(info["dur"], 1) > 1_200_000
            if info["dur"] > 41 or heavy or max(W / info["w"], H / info["h"]) < 0.97:
                print(f"  would shrink {p.relative_to(root)}  {info['w']}x{info['h']} {info['dur']:.0f}s {info['size'] / 1e6:.0f} MB")
                changed += 1
            continue
        old = info["size"]
        if shrink_clip(str(p), W, H):
            changed += 1
            print(f"  {p.relative_to(root)}: {old / 1e6:.0f} MB -> {p.stat().st_size / 1e6:.0f} MB")
    if a.dry_run:
        print(f"{changed} clip(s) would be shrunk. Nothing changed.")
        return
    if a.limit_gb is not None:
        freed = prune_cache(root, a.limit_gb)
        print(f"pruned {freed / 1e9:.2f} GB to stay under {a.limit_gb} GB")
    after = sum(p.stat().st_size for p in root.rglob("*.mp4"))
    print(f"done: {before / 1e9:.2f} GB -> {after / 1e9:.2f} GB ({changed} clip(s) rewritten)")


if __name__ == "__main__":
    main()
