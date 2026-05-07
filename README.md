# Urdu YouTube Transcriber

A web app that transcribes Urdu-first YouTube videos into clean Word documents using local AI. Handles Urdu + English mixed speech — no translation, no data sent to external APIs.

---

## Why this exists

YouTube's auto-captions butcher Urdu (renders it as Hindi/Sanskrit). Most transcription tools translate to English and lose the original speech. This tool preserves:

- Original Urdu script
- Inline English phrases (code-switching)
- Natural spoken flow and paragraph breaks

---

## Stack

| Layer | Tech |
|-------|------|
| Transcription | faster-whisper (Whisper large-v3) |
| Download | yt-dlp |
| API | FastAPI |
| Job queue | Celery + Redis |
| Output | python-docx (.docx) |
| UI | Vanilla HTML/CSS/JS |

---

## Quick start

### 1. Prerequisites

- Python 3.10+
- Redis running locally (`redis-server`)
- FFmpeg installed and on PATH

### 2. Install

```bash
git clone https://github.com/your-username/youtube-urdu-transcriber
cd youtube-urdu-transcriber
pip install -r requirements.txt
```

### 3. Configure

```bash
cp .env.example .env
```

For local development, the defaults work if Redis is running on `localhost` and
you want generated files saved in `./output`.

**YouTube cookies (required):**
YouTube blocks unauthenticated downloads. Export your cookies:
1. Install the [Get cookies.txt LOCALLY](https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc) Chrome extension
2. Go to `youtube.com` while logged in
3. Click the extension → Export → save as `cookies.txt` in the project root
4. Set `COOKIES_FILE=/absolute/path/to/cookies.txt` in `.env`

### 4. Run

**Terminal 1 — API server:**
```bash
KMP_DUPLICATE_LIB_OK=TRUE uvicorn app.main:app --port 8000 --reload
```

**Terminal 2 — Worker:**
```bash
KMP_DUPLICATE_LIB_OK=TRUE celery -A app.tasks worker --loglevel=info --concurrency=1 --pool=solo
```

Open [http://localhost:8000](http://localhost:8000)

---

## Docker

```bash
cp .env.example .env   # edit as needed
docker-compose up --build
```

Docker Compose overrides `REDIS_URL` and `OUTPUT_DIR` to container-safe values.
If you use YouTube cookies, save them as `cookies.txt` in the project root; the
Compose file mounts that file read-only at `/app/cookies.txt`.

---

## Configuration

All settings in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `OUTPUT_DIR` | `./output` | Where audio and .docx files are saved |
| `MODEL_SIZE` | `large-v3` | Whisper model (`tiny`, `base`, `medium`, `large-v3`) |
| `DEVICE` | `cpu` | `cpu` or `cuda` |
| `COMPUTE_TYPE` | `int8` | `int8` (CPU) or `float16` (GPU) |
| `CPU_THREADS` | `8` | Threads for CPU inference |
| `CORS_ORIGINS` | `http://localhost:8000,http://127.0.0.1:8000` | Comma-separated allowed browser origins |
| `COOKIES_FILE` | _(empty)_ | Path to YouTube cookies.txt |

---

## CLI (offline use)

The original command-line tool still works:

```bash
python youtube_urdu_transcriber.py
```

---

## Development

```bash
pip install -r requirements.txt
pytest
ruff check .
```

The unit tests cover URL validation, paragraph grouping, English phrase
formatting, duplicate-line cleanup, and filename sanitization.

---

## Performance

| Hardware | Model | ~20 min video |
|----------|-------|---------------|
| CPU (8 threads) | large-v3 | 40–60 min |
| CPU (8 threads) | medium | 20–30 min |
| GPU (A10G) | large-v3 | 2–3 min |

For production, run the worker on a GPU instance (e.g. RunPod, Lambda Labs). Change `.env`:
```
DEVICE=cuda
COMPUTE_TYPE=float16
```

---

## How it works

1. User pastes a direct YouTube video URL -> FastAPI validates it and creates a Celery job
2. Worker downloads audio with yt-dlp
3. Whisper large-v3 transcribes segment by segment (Urdu-first)
4. Segments grouped into paragraphs by pause detection
5. English phrases ≥4 words get their own line for readability
6. Output saved as `.docx` with Segoe UI font
7. User downloads the file from the browser

Progress updates are polled by the UI as segments complete.

---

## Credits

This project is based on the original work by DrArifAlvi:
https://github.com/DrArifAlvi/youtube-urdu-transcriber

Modified and extended with additional features.
