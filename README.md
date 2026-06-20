# MK+ — Free Multi-Purpose AI (Text, Image, Voice, Video)

MK+ is a single ChatGPT/Gemini-style chat interface with 4 modes:

- **Text** — content writing, ideas, scripts, summaries (free Pollinations text API)
- **Image** — AI image generation from a description (free Pollinations image API)
- **Voice** — AI narration/voiceover in English, Urdu, Hindi (free Microsoft Edge TTS)
- **Video** — full videos (script + AI scenes + voiceover combined into MP4 via `moviepy` + `ffmpeg`)

Pick a mode chip in the input bar, type your request, and MK+ responds inline in the chat.

## Limits (configurable in `app.py`)
- **Text, Image, Voice**: unlimited, fully free.
- Videos **shorter than ~9 minutes**: unlimited.
- Videos of **~10 minutes**: max **5 per day** per browser session (resets daily).

These limits exist because the underlying free APIs (Pollinations) and free hosting
(Railway free tier) have real compute/bandwidth constraints. Long videos (10 min)
need ~50 AI image generations + long TTS + heavy video encoding — this can take
several minutes per video and may time out on the free tier. Reduce
`scene_seconds` / `MAX_DURATION_MINUTES` in `app.py` and `utils.py` if you hit
timeouts.

## Run locally
```bash
pip install -r requirements.txt
# ffmpeg must be installed on your system (apt install ffmpeg / brew install ffmpeg)
python app.py
```
Open http://localhost:5000

## Deploy to Railway
1. Push this folder to a GitHub repository (e.g. named `mk-plus`).
2. On Railway: **New Project → Deploy from GitHub repo** → select `mk-plus`.
3. Railway will detect the `Dockerfile` and build automatically (ffmpeg is
   installed inside the container, so no extra setup needed).
4. Set an environment variable `SECRET_KEY` to any random string (Railway → Variables).
5. Once deployed, open the generated Railway URL — MK+ is live.

## Push to GitHub
```bash
cd mkplus
git init
git add .
git commit -m "Initial commit: MK+ AI video generator"
git branch -M main
git remote add origin https://github.com/<your-username>/mk-plus.git
git push -u origin main
```

## Notes
- No paid API keys are required — everything runs on free public APIs.
- Free image/text APIs (Pollinations) may occasionally be slow or rate-limit;
  the app falls back to placeholder images/text if a request fails.
- Generated videos are stored in `static/videos/`. On Railway's free tier,
  the filesystem is ephemeral — videos may be lost on redeploy/restart.
  For persistent storage, connect cloud storage (e.g. S3) later.
- To support more voices/languages, browse available `edge-tts` voices:
  ```bash
  edge-tts --list-voices
  ```
