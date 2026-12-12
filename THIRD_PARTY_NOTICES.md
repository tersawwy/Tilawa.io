# Third-party notices

Tilawa itself has **no licence file yet** (the author has not chosen one). Everything below keeps its own terms.
"Confirmed" means read from the source named in the last column on 2026-12-12; "unconfirmed" means I could not
verify it and you should check before redistributing.

## Models (downloaded at first run, not bundled)

| Model | Licence | Status | Source |
|---|---|---|---|
| `jonatasgrosman/wav2vec2-large-xlsr-53-arabic` | Apache-2.0 | confirmed | Hugging Face model card metadata |
| `tarteel-ai/whisper-base-ar-quran` | Apache-2.0 | confirmed | Hugging Face model card metadata |
| `openai/whisper-base` (generation config only) | Apache-2.0 | confirmed | Hugging Face model card metadata |

The training data behind these models (Common Voice, Arabic Speech Corpus, Tarteel/EveryAyah recordings) carries its
own terms; they are not redistributed here.

## Fonts (bundled in `assets/fonts/`)

| Font | Licence | Status |
|---|---|---|
| Scheherazade New 4.500 (SIL Global) | SIL Open Font License 1.1 | confirmed (licence text is embedded in the font files) |

Details and removed fonts: `assets/fonts/LICENSES.md`.

## Quran text (bundled in `assets/quran/`)

- Built by `tools/build_quran_data.py` from the Quran.com API v4 (`text_uthmani`), cross-checked against the Tanzil
  Uthmani text. The differences are listed in `docs/text-audit.md`.
- **Quran.com API terms for redistributing this text: unconfirmed.**
- **Tanzil**: its terms (as I know them) allow use of the text verbatim with attribution to tanzil.net and forbid
  modification; **unconfirmed** here. The bundled file is not modified Tanzil text, but check before redistributing.
- Five ayahs still need a reader of Quranic Arabic to review (see `docs/text-audit.md`).

## Services used at runtime (optional)

| Service | Used for | Terms |
|---|---|---|
| Pixabay (API) | nature footage | Pixabay Content License; unconfirmed in detail. Do not redistribute the downloaded clips on their own. |
| Pexels (API) | nature footage | Pexels licence; unconfirmed in detail. Same rule. |
| everyayah.com | benchmark audio only (`tests/bench_sync.py`) | unconfirmed; the audio is downloaded, never committed |
| YouTube via yt-dlp | the recitation you point it at | you are responsible for having permission to use it |

## Python dependencies

Installed from PyPI (see `constraints.txt` for the tested versions): torch, torchaudio, transformers, numpy, Pillow,
moviepy, playwright, PyYAML, requests, yt-dlp, FastAPI, uvicorn. Each has its own licence (mostly BSD/MIT/Apache-2.0;
yt-dlp is the Unlicense). I have not audited the full dependency tree.
