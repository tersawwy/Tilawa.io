# syntax=docker/dockerfile:1
# Tilawa: web app + CLI in one image (CPU only).
#   docker build -t tilawa .
#   docker run --rm -p 127.0.0.1:8765:8765 -v tilawa-data:/data -v tilawa-models:/home/tilawa/.cache/huggingface tilawa

# ── 1. Build the web app ─────────────────────────────────────────────
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# ── 2. Runtime ───────────────────────────────────────────────────────
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    TILAWA_HOST=0.0.0.0 \
    TILAWA_NO_BROWSER=1 \
    TILAWA_CHROMIUM_NO_SANDBOX=1 \
    TILAWA_DATA_DIR=/data/settings \
    TILAWA_OUTPUT_DIR=/data/videos \
    TILAWA_ENCODER=x264 \
    HOME=/home/tilawa

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/*

# Playwright's bundled Node needs libatomic (missing from slim Debian on arm64)
RUN apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only PyTorch first (the default Linux wheels are several GB of CUDA), then the rest,
# pinned to the versions the tests and benchmark were run with.
COPY requirements.txt constraints.txt ./
COPY server/requirements.txt ./server-requirements.txt
RUN pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
RUN pip install -r requirements.txt -r server-requirements.txt -c constraints.txt
RUN python -m playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

COPY . .
COPY --from=web /web/dist ./web/dist

RUN useradd --create-home --uid 1000 tilawa \
 && mkdir -p /data/settings /data/videos /home/tilawa/.cache/huggingface /app/tmp /app/output /app/cache /app/cookies \
 && chown -R tilawa:tilawa /data /home/tilawa /app/tmp /app/output /app/cache /app/cookies
USER tilawa

# settings + finished videos | downloaded models | cached nature footage
VOLUME ["/data", "/home/tilawa/.cache/huggingface", "/app/cache"]
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8765/api/setup', timeout=4).status == 200 else 1)"

# Web app by default. For the command line instead:
#   docker run --rm -v tilawa-data:/data ... tilawa python main.py --url "<YouTube URL>" --output /data/videos/out.mp4
CMD ["python", "-m", "server"]
