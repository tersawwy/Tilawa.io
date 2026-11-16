# Installing Tilawa (Mac)

Tilawa makes a short vertical video of a Quran recitation, with the ayah text synced to the audio, and tells you whether it is right before you post it. It runs on your Mac. Nothing leaves it except the requests for nature footage and Quran text.

## Before you start (once)

You need three free things. Skip any you already have.

1. **Python 3.10 or newer**: download the installer from <https://www.python.org/downloads/>.
2. **Node.js (LTS)**: download the installer from <https://nodejs.org>. It is only used once, to build the app.
3. **ffmpeg**: it cuts the audio and builds the video. In *Terminal*, run:

   ```
   brew install ffmpeg
   ```

   If you don't have Homebrew, install it first from <https://brew.sh> (copy the one line it shows into Terminal).

## Run it

Open *Terminal*, go to the Tilawa folder, and run:

```
./tilawa
```

The first time, it sets itself up (a few minutes) and then opens your browser at `http://127.0.0.1:8765`. After that, `./tilawa` starts in a few seconds. Press **Control-C** in Terminal to stop it.

On the first screen you will:

1. Read and accept the responsible-use notice.
2. See a check of ffmpeg, the video encoder and Chromium. If something is missing, the page shows the one command to paste into Terminal, then press **Check Again**.
3. Download the two language models (about 1.5 GB, one time). You can look around while they download. **Generate Video** switches on when they finish.

## Making a video

Paste a YouTube link, choose where the recitation starts, pick a look, and press **Generate Video**. It takes a few minutes. When it is done, the review screen shows:

- a verdict: **Ready to post**, **Ready, with warnings to check**, or **Blocked**,
- a strip under the video with one block per ayah. Click a block, or a warning mark, to jump to that moment,
- **Download MP4** (always available).

Videos and their check files are saved in `~/Movies/Tilawa` (change it in **Settings**).

Use only recitations you have permission to use. You are responsible for what you publish.

## Settings

- **API keys** are optional. Without a Pixabay or Pexels key, Tilawa draws its own generated background instead of real footage. Keys are stored only on this Mac.
- **TikTok upload** is off. If you turn it on it is labelled Experimental: automated posting may break TikTok's terms of service, it starts as Private, and it asks you to confirm every time. It stays disabled while a video has a blocking problem.

## If something goes wrong

| What you see | What to do |
|---|---|
| "ffmpeg missing" | Run `brew install ffmpeg`, then **Check Again**. |
| "Chromium missing" | Run `.venv/bin/python -m playwright install chromium`, then **Check Again**. |
| "Python 3.10 or newer is needed" | Install a newer Python from python.org and run `./tilawa` again. |
| "Node.js isn't installed" | Install Node.js (LTS) from nodejs.org and run `./tilawa` again. |
| "Port 8765 is already in use" | Tilawa is probably already running. Use `./tilawa --port 8800` to start another copy. |
| A video fails | Open it in the list on the left and choose **Show Log**. The page says what to do. |
| Not enough disk space | Free some space, or choose another output folder in **Settings**. |

To see what the launcher would do without changing anything, run `./tilawa --check`.

Tilawa is tested on macOS only. Windows and Linux are not supported.
