# Changelog

## Unreleased (branch `public-readiness`)

### Safety
- Upload is **opt-in**: nothing is posted unless `--upload` is passed (experimental, may break TikTok's terms). `--no-upload` still works as a no-op.
- QA report with upload gates: surah match margin, alignment confidence, dropped words, estimated timings, text checksum.
- A second run can no longer start while one is using `tmp/` (they used to delete each other's files).
- Plain-language error messages; the stack trace needs `--verbose`.

### Correctness
- The Quran text is bundled, checksummed and cross-checked against a second source (`docs/text-audit.md`). Each ayah is rendered from the full text, never from the words the aligner heard.
- Surah detection reports the runner-up and refuses ambiguous matches; manual ranges are validated.
- Sync benchmark extended (more reciters, degraded audio, edge passages); rendered-video check `tests/verify_render.py`.
- Clip length is taken from the real audio, not the requested duration.

### Features
- Web app (`./tilawa`): New Video, Settings, Running/Failed/All Runs, Review with recitation strip, upload gates.
- Text themes (classic, ivory, gold, nightblue, softcontrast) and eleven footage moods.
- word-pop: `--mood`, `--moody`, `--no-text-panel`.
- `TILAWA_ENCODER=x264` forces the software encoder.

### Fixes
- Footage cache no longer balloons: clips are cropped, scaled and cut after download (4K 300-400 MB originals become ~10-70 MB), the cache is capped (`sourcing.cache_limit_gb`, default 3) and `tools/shrink_cache.py` shrinks an existing cache (a 6.64 GB cache became 2.0 GB).
- word-pop crashed on Pillow 10+ (`Image.ANTIALIAS`).
- Footage downloads run 4 at a time (via `.part` files); the per-mood pool is 6 clips, not 12.

### Packaging
- MIT `LICENSE`, `Dockerfile` + `docker-compose.yml` (CPU image, non-root, volumes for settings/models/footage).
- Fixed `web/package-lock.json`: it was missing Linux-only packages, so `npm ci` failed on Linux.
- `pyproject.toml`, split requirements, `constraints.txt` (the tested versions), ruff config, GitHub workflows, `THIRD_PARTY_NOTICES.md`.
- Removed: the unverified KFGQPC font file, an unused font, a placeholder zip.

### Known limits
- Non-Hafs recitations (Warsh etc.): see README "Responsible use".
- Very melodic (mujawwad) recitation is only partly aligned.
- word-pop renders in Python frame by frame and is slow; mushaf is fast.
- Windows is untested.
