# Tilawa.io

**Turn any Quran recitation on YouTube into a calm, beautifully subtitled vertical video — automatically.**

Give it a YouTube link. It listens to the recitation, works out which surah and ayahs are being recited, and shows each ayah in the Uthmani script at the exact moment the reciter begins it, including repeats and pauses. The ayahs appear over a slow, moving background. It never posts anything unless you explicitly ask (experimental TikTok upload, off by default).

- 🎧 **Accurate sync:** handles repeated ayahs (whole or partial), pauses, late starts, isti'adha/basmala, and clips cut mid-ayah. Benchmarked against exact ground truth on clean everyayah.com recitations: worst error ≤ 0.1 s. Mujawwad (very melodic) recitation is the weak spot, so always look at the review strip before publishing.
- 🕌 **Beautiful text:** SIL Scheherazade New (Uthmani marks, bundled under the OFL), gold ayah markers, gentle fade-ins, long ayahs auto-fit or paginate.
- 🌌 **Living backgrounds:** the sheikh's own video (sharp, then softly blurred as recitation begins), or a calm ambient scene that breathes with the voice.
- 🔎 **Checked, not trusted:** every run writes a QA report (surah match and margin, alignment confidence, dropped words, text checksum) and blocks upload when a gate fails.
- 🆓 **Free and local:** no paid APIs and no required keys. The models run on your machine; the Quran text is bundled with a checksum.

---

## Quick start

```bash
# 1. Prerequisites: Python 3.10+ and ffmpeg
brew install ffmpeg                  # or: sudo apt install ffmpeg

# 2. Install
git clone https://github.com/tersawwy/Tilawa.io.git
cd Tilawa.io
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# 3. Make a video (first run downloads ~1.8 GB of models)
python main.py --url "https://www.youtube.com/watch?v=7RHYNhg8xEg" --duration 45
```

Your video is at `output/final_video.mp4`.

👉 **Full step-by-step guide: [docs/01-getting-started.md](docs/01-getting-started.md)**

---

## Common commands

```bash
# Automatic: surah, ayahs, repeats and pauses detected from the audio
python main.py --url "<YouTube URL>" --duration 45

# Start at a point in a long video
python main.py --url "<YouTube URL>" --start-time 00:12:30 --duration 50

# Use the sheikh's own video as the background
python main.py --url "<YouTube URL>" --duration 45 --background video

# Force the passage if auto-detection gets it wrong
python main.py --url "<YouTube URL>" --surah 67 --start-ayah 1 --end-ayah 5

# Landscape (YouTube) instead of vertical
python main.py --url "<YouTube URL>" --duration 60 --aspect landscape

# Word-pop landscape over a dark waterfall, bare text, moody footage
python main.py --url "<YouTube URL>" --duration 60 --aspect landscape --style word-pop \
  --mood waterfall --moody --no-text-panel

# EXPERIMENTAL: render and post to TikTok (read docs/04-tiktok-upload.md first)
python main.py --url "<YouTube URL>" --duration 45 --upload
```

Prefer a window to a terminal? `./tilawa` starts the local web app (see [INSTALL.md](INSTALL.md)).

| Flag | Default | Description |
|---|---|---|
| `--url` | *(required)* | YouTube URL |
| `--start-time` | `00:00:00` | Where to start in the video |
| `--duration` | `58` | Seconds to cut |
| `--background` | `ambient` | `ambient` (calm moving scene) or `video` (the sheikh's video) |
| `--surah` `--start-ayah` `--end-ayah` | auto | Manual passage (give all three) |
| `--aspect` | `portrait` | `portrait` 1080×1920 or `landscape` 1920×1080 |
| `--style` | `mushaf` | `mushaf` (whole ayah, fast) or `word-pop` (one word at a time; renders frame by frame in Python, roughly 15–25 min for 60 s at 1080p) |
| `--mood` | `auto` | Nature footage theme: rain, mountains, sky, ocean, forest, desert, waterfall, snow, stars, garden, sunrise (mushaf ambient, and word-pop when given) |
| `--text-theme` | `classic` | `classic`, `ivory`, `gold`, `nightblue`, `softcontrast` |
| `--moody` | off | word-pop: darker, navy-tinted, desaturated footage |
| `--no-text-panel` | off | word-pop: bare words, no dark box |
| `--verbose` | off | Show the full stack trace on errors |
| `--output` | `output/final_video.mp4` | Output path |
| `--upload` | off | EXPERIMENTAL: post to TikTok after rendering (browser automation, may break TikTok's terms). Render-only is the default; `--no-upload` is kept as a no-op alias |
| `--config` | `config.yaml` | Config file |

More in the **[Usage Guide](docs/02-usage.md)** and the **[Configuration Reference](docs/03-configuration.md)**.

---

## How it works

```mermaid
flowchart LR
    A["YouTube URL"] --> B["<b>1 · Sourcing</b><br/>yt-dlp cuts the audio<br/>(+ video)"]
    B --> C["<b>2 · Sync</b><br/>listen → locate → align<br/>every word timed"]
    C --> D["<b>3 · Render</b><br/>moving background +<br/>ayah fades, one ffmpeg pass"]
    D --> E["output/final_video.mp4"]
    E -.optional.-> F["<b>4 · Upload</b><br/>TikTok via Playwright"]
```

1. **Sourcing:** yt-dlp downloads exactly the requested section, falling back to a full download and a local trim if YouTube refuses.
2. **Sync:** an Arabic speech model (wav2vec2) and a Quran-tuned Whisper both listen to the audio. A Viterbi search places every heard word in the Quran text, allowing repeats, skips and non-Quran speech. Each run of words is then force-aligned for exact timings. → [Deep dive](docs/deep-dive/sync.md)
3. **Render:** Chromium shapes each ayah in the Uthmani font, and ffmpeg composes the fades over the background with the audio. On Apple Silicon it uses hardware H.264 encoding, so a 45 s clip renders in about 35 s. → [Deep dive](docs/deep-dive/rendering.md)
4. **Upload (optional):** headless Chromium posts to TikTok using your exported browser cookies. → [Guide](docs/04-tiktok-upload.md)

Architecture, workflows and design decisions: **[docs/](docs/README.md)**

---

## Requirements

| | |
|---|---|
| Python | 3.10+ (tested on 3.12) |
| ffmpeg | 5+ on your `PATH` |
| Disk | ~3 GB (models are downloaded once to `~/.cache/huggingface`) |
| RAM | 8 GB minimum, 16 GB recommended |
| OS | macOS (Apple Silicon fastest) or Linux; Windows untested |

**Optional:**
- A free [Pixabay](https://pixabay.com/api/docs/) key (or Pexels) in `.env` for real nature footage (`cp .env.example .env`). Without one Tilawa draws its own generated background.
- TikTok cookies for posting.

---

## Documentation

| Guide | |
|---|---|
| [Getting Started](docs/01-getting-started.md) | Install and first video, step by step |
| [Usage Guide](docs/02-usage.md) | Flags, recipes, choosing clips |
| [Configuration](docs/03-configuration.md) | Every setting |
| [TikTok Upload](docs/04-tiktok-upload.md) | Cookies, captions, privacy |
| [Architecture](docs/05-architecture.md) · [Workflows](docs/06-workflows.md) | How it's built |
| [Testing](docs/07-testing.md) | Unit tests and the sync benchmark |
| [Troubleshooting & FAQ](docs/08-troubleshooting.md) | Fixes for common problems |

---

## Data sources

| Source | Used for | Auth |
|---|---|---|
| [Quran.com API v4](https://api.quran.com/api/v4) · [Tanzil](https://tanzil.net) | Only to *build* the bundled Quran text (`tools/build_quran_data.py`); runs never touch them | none |
| [Hugging Face](https://huggingface.co) | [`wav2vec2-large-xlsr-53-arabic`](https://huggingface.co/jonatasgrosman/wav2vec2-large-xlsr-53-arabic), [`whisper-base-ar-quran`](https://huggingface.co/tarteel-ai/whisper-base-ar-quran) | none |
| [Pexels](https://www.pexels.com/api/) / [Pixabay](https://pixabay.com/api/docs/) | Optional stock footage | free key |
| [everyayah.com](https://everyayah.com) | Per-ayah audio for the sync benchmark | none |

---

## Responsible use

- This is a tool for presenting recitations, not for re-uploading other people's work. **Only use recordings you have permission to use**, and credit the reciter. You are responsible for what you publish.
- The detector and aligner are machine learning. They can be wrong, especially on very melodic (mujawwad) recitation, non-Hafs readings (Warsh and others are **not** detected yet) and noisy audio. **A person who knows the text should check a video before it is published.** The QA report helps, it does not replace that.
- The bundled Quran text has five ayahs still waiting for review by a reader of Quranic Arabic (see `docs/text-audit.md`).
- Licences and unconfirmed terms of everything bundled or used: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

## ⚠️ About TikTok automation

Browser-automated posting violates TikTok's Terms of Service. Use a dedicated account, keep `tiktok.privacy: "private"` while testing, expect to re-export cookies about every 30 days, and expect UI changes to break it occasionally. Rendering without `--upload` and posting by hand always works.

---

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q          # ~136 offline tests, ~20 s
python tests/verify_render.py      # renders a clip and checks the right ayah is on screen (network + browser)
python tests/bench_sync.py         # sync accuracy vs exact ground truth (network + models)
```
