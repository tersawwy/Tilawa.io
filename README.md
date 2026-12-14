<div align="center">

# Tilawa

**Turn a Quran recitation on YouTube into a calm, subtitled video, with the text checked against the audio.**

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Docker](https://img.shields.io/badge/docker-ready-2496ED)
![Open source](https://img.shields.io/badge/open%20source-yes-brightgreen)

</div>

Tilawa is **free and open-source software** (MIT licence). You give it a YouTube link. It listens to the recitation,
works out which surah and ayahs are being recited, and shows each ayah in Uthmani script at the moment the reciter
begins it, over a slow, moving background. Repeats, pauses and late starts are handled. It runs entirely on your own
computer, needs no paid service and no account, and **never posts anything anywhere unless you explicitly ask it to**.

> **Please read [Responsible use](#responsible-use) before publishing anything.** The detection is machine learning.
> It can be wrong, and a person who knows the recitation should always check a video before it goes public.

---

## Contents

1. [Features](#features)
2. [Choose how to install](#choose-how-to-install)
3. [Option A: Docker (any computer)](#option-a-docker-recommended)
4. [Option B: Mac launcher](#option-b-mac-launcher)
5. [Option C: manual install (macOS / Linux)](#option-c-manual-install-macos--linux)
6. [Windows](#windows)
7. [First run: what to expect](#first-run-what-to-expect)
8. [Make your first video](#make-your-first-video)
9. [Command-line reference](#command-line-reference)
10. [Looks: styles, footage moods, text themes](#looks-styles-footage-moods-text-themes)
11. [Reading the QA report](#reading-the-qa-report)
12. [Configuration](#configuration)
13. [How it works](#how-it-works)
14. [Accuracy and known limits](#accuracy-and-known-limits)
15. [Responsible use](#responsible-use)
16. [TikTok upload (experimental, off by default)](#tiktok-upload-experimental-off-by-default)
17. [Troubleshooting](#troubleshooting)
18. [Development and testing](#development-and-testing)
19. [Contributing](#contributing)
20. [License and third-party material](#license-and-third-party-material)

---

## Features

- **Automatic sync.** Finds the surah and ayah range from the audio and times every word. Handles whole or partial
  repeats, pauses, isti'adha and basmala, and clips that start or end mid-ayah.
- **Text you can trust.** The Quran text is **bundled and checksummed** (6,236 ayahs), cross-checked against a second
  source, and each ayah is drawn from that text, never from what the speech model "heard". See
  [`docs/text-audit.md`](docs/text-audit.md).
- **A check before you publish.** Every video gets a QA report: how sure the surah match is, alignment confidence,
  dropped words, estimated timings. Problems that matter block the optional upload.
- **Two looks.** *Mushaf*: the whole ayah fades in and out (fast). *Word-pop*: one word at a time (slow, see
  [Performance](#performance)).
- **Backgrounds.** Calm nature footage in eleven moods (rain, mountains, waterfall, stars, ...), the reciter's own
  video softly blurred, or a generated animated scene that needs no download.
- **Five text themes**, portrait (9:16) or landscape (16:9).
- **A local web app** (`./tilawa` or Docker) and a command-line tool. Both do the same work.
- **No paid APIs, no accounts.** The only optional keys are free Pixabay/Pexels keys for real nature footage.

## Choose how to install

| I want... | Use |
|---|---|
| The least fuss, on Mac, Linux or Windows | **[Option A: Docker](#option-a-docker-recommended)** |
| The fastest rendering on an Apple Silicon Mac | **[Option B: Mac launcher](#option-b-mac-launcher)** (uses the Mac's hardware video encoder) |
| To hack on the code, or use only the command line | **[Option C: manual install](#option-c-manual-install-macos--linux)** |

Rough disk use for any option: about 1.6 GB of speech models (downloaded once), about 0.6 GB for Chromium, about
1 GB of Python packages (PyTorch is most of it), and the nature footage cache. Footage clips are shrunk after download
to what a video can use (roughly 10-70 MB each, not the 300-400 MB 4K originals) and the cache is capped at 3 GB;
see [Disk space](#disk-space).

---

## Option A: Docker (recommended)

You need [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on Mac/Windows, Docker Engine on Linux).
Nothing else: Python, ffmpeg and Chromium are inside the image. The image is CPU-only and always uses the software
H.264 encoder, so it renders more slowly than a Mac using hardware encoding.

**Step 1. Get the code**

```bash
git clone https://github.com/tersawwy/Tilawa.io.git
cd Tilawa.io
```

**Step 2. Build and start** (the first build downloads a few GB and takes several minutes)

```bash
docker compose up --build
```

**Step 3. Open the app** at <http://127.0.0.1:8765>

**Step 4. Download the models** the first time the app asks (about 1.6 GB, once; they are kept in a Docker volume).

Your settings and finished videos live in the `tilawa-data` volume, at `/data/videos` inside the container. To copy a
video out:

```bash
docker compose cp tilawa:/data/videos ./videos
```

**Optional: nature footage keys.** Create a file called `.env` next to `docker-compose.yml`:

```
PIXABAY_API_KEY=your-key-here
```

then `docker compose up` again. Without a key, Tilawa draws its own animated background.

**Without Compose**

```bash
docker build -t tilawa .
docker run --rm -p 127.0.0.1:8765:8765 \
  -v tilawa-data:/data -v tilawa-models:/home/tilawa/.cache/huggingface -v tilawa-footage:/app/cache \
  tilawa
```

**Use the command line inside Docker instead of the web app**

```bash
docker run --rm -v tilawa-data:/data -v tilawa-models:/home/tilawa/.cache/huggingface tilawa \
  python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --duration 45 --output /data/videos/my-video.mp4
```

> **Security note:** the web app has **no login**. The commands above publish the port on `127.0.0.1` only, so only
> your own computer can reach it. Do not change that to `0.0.0.0:8765` on a shared network or server.

---

## Option B: Mac launcher

For macOS (Apple Silicon is fastest). Step by step:

**Step 1. Install three free tools** (skip any you have)

1. **Python 3.10 or newer** from <https://www.python.org/downloads/>.
2. **Node.js (LTS)** from <https://nodejs.org>. It is used once, to build the web app.
3. **ffmpeg**. In *Terminal*: `brew install ffmpeg` (get Homebrew first from <https://brew.sh> if you don't have it).

**Step 2. Get the code**

```bash
git clone https://github.com/tersawwy/Tilawa.io.git
cd Tilawa.io
```

**Step 3. Start it**

```bash
./tilawa
```

The first time, it creates a private Python environment, installs the packages, installs Chromium and builds the web
app (a few minutes). Then it opens <http://127.0.0.1:8765>. After that it starts in seconds. Press **Control-C** in
Terminal to stop it.

Useful options: `./tilawa --check` (show what it would do, change nothing), `./tilawa --port 8800`.
More detail and a fix-it table: [INSTALL.md](INSTALL.md).

Finished videos are saved in `~/Movies/Tilawa` (change this in **Settings**).

---

## Option C: manual install (macOS / Linux)

For the command line, or if you want to work on the code.

**Step 1. System tools**

```bash
# macOS
brew install ffmpeg python@3.12

# Debian / Ubuntu
sudo apt update && sudo apt install -y ffmpeg python3 python3-venv python3-pip
```

You need Python 3.10 or newer and ffmpeg 5 or newer (`ffmpeg -version`).

**Step 2. Get the code and make a virtual environment**

```bash
git clone https://github.com/tersawwy/Tilawa.io.git
cd Tilawa.io
python3 -m venv .venv
source .venv/bin/activate
```

**Step 3. Install the Python packages**

On Linux without a GPU, install the small CPU-only PyTorch first. It avoids a multi-GB CUDA download:

```bash
pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
```

Then, on any system:

```bash
pip install -r requirements.txt -c constraints.txt          # the versions the tests ran with
pip install -r server/requirements.txt -c constraints.txt   # only needed for the web app
```

**Step 4. Install Chromium** (draws the Arabic text with correct shaping)

```bash
python -m playwright install chromium          # on Linux add --with-deps if system libraries are missing
```

**Step 5. Make a video** (the first run downloads about 1.6 GB of models)

```bash
python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --duration 45
```

Your video is `output/final_video.mp4`, with a QA report beside it (`final_video.qa.json`).

**Step 6 (optional). Run the web app**

```bash
cd web && npm ci && npm run build && cd ..     # once
python -m server                               # then open http://127.0.0.1:8765
```

## Windows

Windows is **not tested**. The reliable route is [Docker Desktop](#option-a-docker-recommended), or WSL2 with Ubuntu
and the Linux steps above.

---

## First run: what to expect

1. The web app shows a short **responsible-use notice**. Read it, then accept.
2. It **checks your tools**: ffmpeg, a video encoder, Chromium. If one is missing it shows the exact command to run,
   then **Check Again**.
3. It offers to **download the two speech models** (about 1.6 GB, one time). You can look around meanwhile.
   **Generate Video** switches on when they finish.
4. Models are stored in the Hugging Face cache (`~/.cache/huggingface`, or the `tilawa-models` volume in Docker). The
   exact model versions are pinned in [`modules/model_revisions.py`](modules/model_revisions.py).

Only two things leave your computer: the YouTube download (yt-dlp), and optional footage requests to Pixabay/Pexels.
The speech models run locally.

## Make your first video

**In the web app**

1. Open <http://127.0.0.1:8765> and choose **New Video**.
2. Paste a YouTube link to a recitation you have permission to use.
3. Choose where the recitation starts, how long a clip to cut, and a look (style, mood, text theme).
4. Press **Generate Video** and wait. A progress view shows the stages: download, listen and align, render.
5. The **Review** screen shows a verdict (**Ready to post**, **Ready, with warnings to check**, or **Blocked**) and a
   strip with one block per ayah. Click a block or a warning mark to jump to that moment. Check it by ear.
6. **Download MP4** is always available.

**On the command line**

```bash
python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --start-time 00:12:30 --duration 50
```

---

## Command-line reference

```
python main.py --url URL [options]
```

| Flag | Default | What it does |
|---|---|---|
| `--url` | *(required)* | YouTube link |
| `--start-time` | `00:00:00` | Where to start in the video (`HH:MM:SS`) |
| `--duration` | `58` | Seconds to cut |
| `--style` | `mushaf` | `mushaf` (whole ayah fades in) or `word-pop` (one word at a time) |
| `--background` | `ambient` | mushaf only: `ambient` (nature footage or generated scene) or `video` (the reciter's video, softly blurred) |
| `--mood` | `auto` | footage theme: `rain`, `mountains`, `sky`, `ocean`, `forest`, `desert`, `waterfall`, `snow`, `stars`, `garden`, `sunrise`. `auto` picks one per surah. In word-pop it applies when given explicitly |
| `--aspect` | `portrait` | `portrait` 1080×1920 or `landscape` 1920×1080 |
| `--text-theme` | `classic` | `classic`, `ivory`, `gold`, `nightblue`, `softcontrast` |
| `--moody` | off | word-pop: darker, navy-tinted, desaturated footage |
| `--no-text-panel` | off | word-pop: bare words, no dark box |
| `--surah` `--start-ayah` `--end-ayah` | auto | Force the passage. Give all three or none |
| `--output` | `output/final_video.mp4` | Output file |
| `--config` | `config.yaml` | Config file |
| `--verbose` | off | Show the full stack trace if something fails |
| `--upload` | off | **Experimental**: post to TikTok afterwards. See [TikTok](#tiktok-upload-experimental-off-by-default) |

Examples:

```bash
# Automatic: surah, ayahs, repeats and pauses are detected from the audio
python main.py --url "<YouTube URL>" --duration 45

# Force the passage if auto-detection picks the wrong one
python main.py --url "<YouTube URL>" --surah 67 --start-ayah 1 --end-ayah 5

# Use the reciter's own video as the background
python main.py --url "<YouTube URL>" --duration 45 --background video

# Landscape, rain footage, gold text
python main.py --url "<YouTube URL>" --duration 60 --aspect landscape --mood rain --text-theme gold

# Word-pop over a dark waterfall, bare text
python main.py --url "<YouTube URL>" --duration 60 --aspect landscape --style word-pop \
  --mood waterfall --moody --no-text-panel
```

Only one render can use the working folder at a time. A second run exits with a clear message instead of corrupting
the first.

### Performance

- **Mushaf** composes everything in one ffmpeg pass and is fast. With the hardware H.264 encoder on an Apple Silicon
  Mac it usually takes a few minutes for a short clip. In Docker it uses the CPU software encoder and is slower
  (`TILAWA_ENCODER=x264` forces this on any machine). Measured: a 20 s clip rendered end to end inside Docker on an
  Apple Silicon Mac (software encoder, generated background, models already downloaded) in about 1 min 44 s.
- **Word-pop** draws every frame in Python. A 60 s, 1080p clip took **about 24 minutes** on an Apple Silicon Mac.
  Use mushaf when you want speed.
- Most of the "listen and align" time is the two speech models running on your CPU/GPU.
- The first run for a new footage mood downloads about 6 clips (4 at a time). They are cached afterwards.

---

## Looks: styles, footage moods, text themes

- **Style `mushaf`:** the full ayah (with its end marker) fades in as the reciter begins it and fades out after.
  Long ayahs shrink to fit, then split into pages.
- **Style `word-pop`:** one word at a time, timed to the voice.
- **Background `ambient`:** real nature footage if you have a Pixabay or Pexels key (free), otherwise a generated
  animated scene that follows the voice. You can also drop your own `.mp4` files into
  `cache/nature/<portrait|landscape>/<mood>/`.
- **Background `video`:** the YouTube video itself, sharp until the recitation starts, then softly blurred.
- **Text themes:** `classic` (white), `ivory`, `gold`, `nightblue`, `softcontrast` (extra edge darkening for bright
  footage). Add your own under `render.text_themes` in `config.yaml`.

---

## Reading the QA report

Every render writes `<video>.qa.json` and prints a summary:

```
QA report
Surah 7, ayahs 103–106 (auto, score 0.67, margin 0.27)
53 words, 1 segment(s), 0 repeat(s); confidence mean -1.368 min -1.368
heard-timing words: 0; dropped tail words: 0
Scope: checked against the Hafs 'an 'Asim text only; other readings (e.g. Warsh) are NOT detected, ...
Upload: allowed
```

| Field | Meaning |
|---|---|
| **score / margin** | How well the audio matches the detected surah, and by how much it beat the runner-up. A narrow margin is a warning |
| **segments / repeats** | Runs of recited words, and how many go back over earlier text |
| **confidence** | Alignment confidence per segment. Weak segments are flagged |
| **heard-timing words** | Words whose timing was only estimated because alignment was too weak. This **blocks upload** |
| **dropped tail words** | Inaudible words at the very end that were dropped |
| **gates (blocking)** | Problems that stop the optional upload |
| **warnings** | Things to check by ear before publishing |
| **scope** | What is *not* checked (non-Hafs readings) |

The report **helps**, it does not replace listening.

---

## Configuration

Settings live in [`config.yaml`](config.yaml) (every key is commented). The most useful ones:

| Key | What it does |
|---|---|
| `video.duration`, `video.fps` | Default clip length, frame rate |
| `output.aspect` | `portrait` or `landscape` |
| `render.style`, `render.background`, `render.text_theme` | Defaults for the flags above |
| `render.text.*` | Font sizes, spacing, text zone |
| `render.word_pop.panel` | `false` removes the dark box behind word-pop words |
| `background.brightness`, `background.dim_color`, `background.desaturate` | How dark and moody word-pop footage is |
| `sourcing.moods` | The search words for each footage mood: add your own |
| `sourcing.mood_pool`, `sourcing.clips_per_video` | Clips cached per mood (6), and used per video (6) |
| `sourcing.cache_limit_gb` | Footage cache cap (3). Least recently used clips are deleted above it and re-download on demand |
| `sync.*` | Detection thresholds and alignment costs |
| `qa.*` | Gate thresholds |

**API keys** are optional and go in a `.env` file (copy [`.env.example`](.env.example)). `.env` is git-ignored.

```
PIXABAY_API_KEY=...      # nature footage (tried first)
PEXELS_API_KEY=...       # nature footage (second choice)
```

**Environment variables:** `TILAWA_ENCODER=x264` (force software encoding), `TILAWA_VERBOSE=1` (stack traces),
`TILAWA_DATA_DIR` / `TILAWA_OUTPUT_DIR` (where the web app keeps settings and videos), `TILAWA_HOST` (web app bind
address; keep `127.0.0.1` unless you are in Docker).

---

## How it works

```mermaid
flowchart LR
    A["YouTube URL"] --> B["1 Sourcing<br/>yt-dlp cuts the audio<br/>(+ video / footage)"]
    B --> C["2 Sync<br/>listen → locate → align<br/>every word timed"]
    C --> Q["QA report<br/>+ upload gates"]
    C --> D["3 Render<br/>background + text<br/>one ffmpeg pass"]
    D --> E["video.mp4"]
    E -.optional, off by default.-> F["4 Upload<br/>TikTok"]
```

1. **Sourcing.** yt-dlp downloads only the section you asked for (falling back to a full download and trim if
   YouTube refuses), plus the video or footage for the background.
2. **Sync.** Two speech models listen: wav2vec2 (keeps repeats, gives character timing) and a Quran-tuned Whisper
   (clean spelling, used to detect the surah). A Viterbi search places every heard word in the Quran text, allowing
   repeats, skips and non-Quran speech. Each run of words is then force-aligned for exact timings.
3. **Render.** Headless Chromium shapes each ayah in Scheherazade New (so every Uthmani mark is placed correctly), and
   ffmpeg composes the fades over the background and adds the audio.
4. **Upload** (optional, off by default): browser automation for TikTok.

Deeper notes: [`docs/`](docs/README.md), including the [sync deep dive](docs/deep-dive/sync.md).

---

## Accuracy and known limits

Stated plainly, with how each was measured:

- **Sync accuracy.** The benchmark builds clips from everyayah.com per-ayah recordings, so every ayah's start time is
  known exactly. On 2026-12-14 the full matrix (clean murattal, slow and fast reciters, edge passages, reverb, noise,
  music beds, mujawwad) gave **22 of 23 cases passing** (targets: median ≤ 0.3 s, max ≤ 0.6 s; hard cases max ≤ 1.0 s),
  with no missed or extra ayahs. The one failure is a Minshawy *mujawwad* clip where one ayah start was detected
  **3.1 s early**. Run it yourself: `python tests/bench_sync.py`.
- **On screen.** A rendered clip with known ayah starts showed each ayah appearing **0.28–0.35 s** after its true
  start (target ≤ 0.5 s), the same with the hardware and the software encoder (`tests/verify_render.py`). If your clip
  starts exactly on the first word there is no room for the lead-in, and the first ayah appears about 0.6 s late.
- **Mujawwad** (very melodic, drawn-out recitation) is only partly aligned. Check the review strip carefully.
- **Only the Hafs 'an 'Asim reading is checked.** Other readings, such as Warsh, are **not detected**. On 35 test
  runs no signal separated Warsh from Hafs reliably, so Tilawa does not guess ([numbers](docs/riwaya-measurements.md)).
  Wrong text can look completely normal, so know what you are publishing.
- **Five ayahs of the bundled text** (5:52, 11:13, 27:26, 80:25, 11:31) still need review by a reader of Quranic
  Arabic. They differ between the two sources we compared; see [`docs/text-audit.md`](docs/text-audit.md).
- **Long or noisy audio**, a sheikh talking over the recitation, music, or several recitations at once can confuse
  detection. Use `--surah/--start-ayah/--end-ayah` to force the passage.
- **Windows** is untested. **Linux** is tested through the Docker image only (Debian, arm64; x86-64 is not tested).
- The web app has some screens that were built but not exercised: the missing-dependency first-run state, the
  model-download retry, the disk-full screen and the system notification.

---

## Disk space

Where the space goes, and how to get it back:

| What | Where | Typical size | To free it |
|---|---|---|---|
| Speech models (needed) | `~/.cache/huggingface` | about 1.6 GB | keep; deleting means re-downloading |
| Nature footage (a cache) | `cache/nature/` | capped at 3 GB (`sourcing.cache_limit_gb`) | `python tools/shrink_cache.py` shrinks old clips in place; deleting the folder is safe, clips re-download when a mood is used |
| Python packages | `.venv/` | about 1 GB | needed |
| Chromium | `~/Library/Caches/ms-playwright` (Mac) | about 0.6 GB | needed |
| Videos you made | `output/`, `~/Movies/Tilawa`, the Docker `tilawa-data` volume | your files | delete what you no longer need |
| Docker image | Docker's disk | about 3.6 GB | `docker image rm tilawa`, then `docker builder prune` |

Footage clips are shrunk automatically right after they download: cropped to the centre the renderer can show, scaled
to the frame size, cut to 40 s and stripped of audio. Before this, a portrait video pulled 4K originals (300-400 MB
each), which is how an early cache reached 6.6 GB; the same cache is now 2.0 GB. `python tools/shrink_cache.py
--dry-run` shows what would shrink without changing anything.

---

## Responsible use

- Tilawa presents recitations. It is **not** a way to re-upload other people's work. **Only use recordings you have
  permission to use**, and credit the reciter. You are responsible for what you publish and for following the rules
  of the platforms you publish on.
- The software is machine learning. It can be wrong. **A person who knows the recitation and the text must check each
  video before it is published.** The QA report is a helper, not a guarantee.
- Treat the Quran with the respect it deserves: no mixing recitation with disrespectful content, and no changing the
  text.
- Licences and unconfirmed terms of everything bundled or used: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

## TikTok upload (experimental, off by default)

Nothing is posted unless you pass `--upload` (or switch it on in the web app's Settings, where it is labelled
Experimental and asks every time).

- It works by **browser automation**, which **may break TikTok's Terms of Service**. Your account could be restricted.
  Use a dedicated test account and keep `tiktok.privacy: "private"` while testing.
- You must export your own TikTok cookies (they are never part of this repository; `cookies/` is git-ignored).
  Cookies expire about every 30 days, and TikTok interface changes can break the uploader at any time.
- A video with a blocking QA problem (for example, a failed text checksum) cannot be uploaded. Landscape renders are
  never uploaded.
- The uploader has never been run against TikTok for real as part of this project's tests.
- Rendering without `--upload` and posting by hand always works.

Setup guide: [`docs/04-tiktok-upload.md`](docs/04-tiktok-upload.md).

---

## Troubleshooting

| Problem | What to do |
|---|---|
| `ffmpeg was not found` | Install it (`brew install ffmpeg` / `sudo apt install ffmpeg`), or use Docker |
| `Chromium is missing` | `python -m playwright install chromium` (add `--with-deps` on Linux) |
| Web app says "Chromium missing" right after installing | An old server is still running. Stop it (Control-C), then start again, and press **Check Again** |
| `Port 8765 is already in use` | Tilawa is probably already running. Use `./tilawa --port 8800` |
| `another Tilawa run is already using tmp/` | Wait for the other render to finish (or stop it), then retry |
| The wrong surah was detected | Force the passage: `--surah N --start-ayah A --end-ayah B` |
| `Ambiguous` / low match score | The audio is too noisy or short, or two surahs are similar. Pick a cleaner section or force the passage |
| "The video can't be downloaded" | It is private, age-restricted, removed or region-blocked. Try another link. If many links fail: `pip install -U yt-dlp` |
| Network problem | Check your connection. Models and footage need internet only on first use |
| Word-pop is very slow | Expected (about 24 min for 60 s at 1080p). Use `--style mushaf` |
| The video is too bright or the text is hard to read | Try `--text-theme softcontrast`, or for word-pop add `--moody` |
| Out of memory | Close other apps and use a shorter `--duration` |
| Disk full / Tilawa uses too much space | See [Disk space](#disk-space) |
| Anything else | Re-run with `--verbose` and open an issue with the output (remove anything private first) |

More: [`docs/08-troubleshooting.md`](docs/08-troubleshooting.md).

---

## Development and testing

```bash
pip install -r requirements-dev.txt -c constraints.txt
python -m playwright install chromium

ruff check .                          # lint
python -m pytest -q -m "not slow"     # ~140 offline tests, about 20 s, no models or network needed
python tests/verify_render.py         # renders a clip, checks the right ayah is on screen (network + browser)
python tests/bench_sync.py            # sync accuracy against exact ground truth (network + models)
python tools/font_audit.py            # font covers every codepoint in the bundled text
python tools/build_quran_data.py --verify    # bundled text checksum + two-source comparison
```

Continuous integration (`.github/workflows/ci.yml`) runs lint and the offline tests on every push. The workflow files
have been checked locally only; the first real GitHub run is pending.

Project layout:

```
main.py                   command-line entry point
modules/                  sourcing, sync, quran_align, qa, ayah_layer, renderer, backgrounds, uploader
server/  web/             the local web app (FastAPI + React)
assets/quran/             the bundled, checksummed Quran text
assets/fonts/             Scheherazade New (SIL OFL)
tools/                    build the text data, audit fonts
tests/                    offline tests, sync benchmark, render verification
docs/                     guides and deep dives
```

## Contributing

Contributions are welcome: bug reports, a Quranic-Arabic reader reviewing the flagged ayahs, other recitations for the
benchmark (with permission), translations of the web app, and code. Please read [CONTRIBUTING.md](CONTRIBUTING.md)
first. The two rules that matter most: **never display text the aligner "heard"** (always the bundled text), and
**never post automatically**.

Version history: [CHANGELOG.md](CHANGELOG.md).

## License and third-party material

Tilawa's own code is **open source under the [MIT License](LICENSE)**.

The MIT licence covers Tilawa's code only. Other material keeps its own terms:

- **Fonts:** Scheherazade New, SIL Open Font License 1.1.
- **Models:** `jonatasgrosman/wav2vec2-large-xlsr-53-arabic`, `tarteel-ai/whisper-base-ar-quran`, Apache-2.0
  (downloaded at first run, not bundled).
- **Quran text:** built from the Quran.com API and checked against Tanzil. Redistribution terms are **unconfirmed**.
- **Footage:** Pixabay and Pexels clips are downloaded on your machine and subject to their licences.

Full list, with what is confirmed and what is not: **[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)**.

---

<div align="center">

*Built to present the Quran with care. If you find a mistake in the text or the timing, please report it.*

</div>
