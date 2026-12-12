# Contributing

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -c constraints.txt
python -m playwright install chromium
```

## Before you open a PR
```bash
ruff check .
python -m pytest -q -m "not slow"     # ~136 offline tests, ~20 s, no models or network needed
```
Slow checks (network, models, a browser):
```bash
python tests/bench_sync.py            # sync accuracy against exact ground truth
python tests/verify_render.py         # right ayah on screen at the right time
```

## Ground rules
- **Never render text the aligner "heard".** Display text comes from the bundled Quran data (`modules/quran_text.py`); heard words only decide timing. Don't edit `assets/quran/` by hand: change `tools/build_quran_data.py` and regenerate (the checksum is verified on every start).
- **Never post anything automatically.** Upload stays opt-in and every gate in `modules/qa.py` must keep blocking it.
- Changes to sync (`modules/quran_align.py`, `modules/sync.py`) need before/after numbers from `tests/bench_sync.py` in the PR.
- Don't add fake bold (`font-weight`, text-stroke) to the renderer HTML; it breaks the Uthmani marks.
- Keep `--no-upload` out of new docs; it is only a compatibility alias.
- Don't commit `.env`, `cookies/`, `cache/`, `tmp/`, `output/`, or audio you don't have the right to share.

## Layout
`main.py` (CLI) → `modules/sourcing.py` → `modules/sync.py` (+ `quran_align.py`, `qa.py`) → `modules/renderer.py` / `ayah_layer.py` / `backgrounds.py`. The web app is `server/` (FastAPI) + `web/` (React). See `docs/`.
