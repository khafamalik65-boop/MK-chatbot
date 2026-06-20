import os
import sqlite3
import uuid
from datetime import date
from flask import Flask, render_template, request, jsonify, session, send_from_directory

from utils import (
    ensure_dirs,
    generate_text,
    generate_image_url,
    generate_voice_file,
    generate_script,
    generate_image,
    generate_speech,
    build_video,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mkplus-secret-key-change-me")

ensure_dirs()

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "usage.db")

LONG_VIDEO_THRESHOLD = 9      # minutes; duration >= this is treated as a "long" (10 min) video
DAILY_LONG_LIMIT = 5          # max long videos per day per user/session
MAX_DURATION_MINUTES = 10      # hard cap for video generation


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS usage (
            session_id TEXT,
            usage_date TEXT,
            long_count INTEGER DEFAULT 0,
            PRIMARY KEY (session_id, usage_date)
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


def get_session_id():
    if "sid" not in session:
        session["sid"] = str(uuid.uuid4())
    return session["sid"]


def get_long_count(sid, today):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        "SELECT long_count FROM usage WHERE session_id=? AND usage_date=?", (sid, today)
    )
    row = cur.fetchone()
    conn.close()
    return row[0] if row else 0


def check_and_increment_video_limit(is_long):
    sid = get_session_id()
    today = date.today().isoformat()
    long_count = get_long_count(sid, today)

    if is_long:
        if long_count >= DAILY_LONG_LIMIT:
            return False
        long_count += 1
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """
            INSERT INTO usage (session_id, usage_date, long_count) VALUES (?,?,?)
            ON CONFLICT(session_id, usage_date) DO UPDATE SET long_count=?
            """,
            (sid, today, long_count, long_count),
        )
        conn.commit()
        conn.close()
    return True


@app.route("/")
def index():
    sid = get_session_id()
    today = date.today().isoformat()
    long_count = get_long_count(sid, today)
    remaining = max(0, DAILY_LONG_LIMIT - long_count)
    return render_template(
        "index.html",
        remaining=remaining,
        daily_limit=DAILY_LONG_LIMIT,
        max_minutes=MAX_DURATION_MINUTES,
    )


@app.route("/generate", methods=["POST"])
def generate():
    data = request.get_json(silent=True) or {}
    mode = (data.get("mode") or "text").strip().lower()
    prompt = (data.get("prompt") or "").strip()
    voice = data.get("voice", "en-US-AriaNeural")

    if not prompt:
        return jsonify({"error": "Please enter a prompt."}), 400

    try:
        if mode == "text":
            result = generate_text(prompt)
            return jsonify({"mode": "text", "text": result})

        elif mode == "image":
            url = generate_image_url(prompt, seed=uuid.uuid4().int % 100000, width=1024, height=1024)
            return jsonify({"mode": "image", "image_url": url})

        elif mode == "voice":
            filename = generate_voice_file(prompt, voice)
            return jsonify({"mode": "voice", "audio_url": f"/audio/{filename}"})

        elif mode == "video":
            try:
                duration = float(data.get("duration", 1))
            except (TypeError, ValueError):
                duration = 1.0

            duration = max(0.25, min(duration, MAX_DURATION_MINUTES))
            is_long = duration >= LONG_VIDEO_THRESHOLD

            if not check_and_increment_video_limit(is_long):
                return jsonify(
                    {
                        "error": f"Daily limit of {DAILY_LONG_LIMIT} long (10 min) videos reached. "
                        f"Try a shorter video or come back tomorrow."
                    }
                ), 429

            video_path = build_video_pipeline(prompt, duration, voice)
            filename = os.path.basename(video_path)
            return jsonify({"mode": "video", "video_url": f"/videos/{filename}"})

        else:
            return jsonify({"error": "Unknown mode."}), 400

    except Exception as e:
        return jsonify({"error": f"Generation failed: {e}"}), 500


def build_video_pipeline(topic, duration, voice):
    scene_seconds = 12
    total_seconds = int(duration * 60)
    num_scenes = max(1, round(total_seconds / scene_seconds))

    scenes = generate_script(topic, num_scenes, total_seconds)

    scene_files = []
    for i, scene_text in enumerate(scenes):
        audio_path = generate_speech(scene_text, voice, i)
        image_path = generate_image(scene_text, topic, i)
        scene_files.append((image_path, audio_path))

    return build_video(scene_files, topic)


@app.route("/videos/<filename>")
def videos(filename):
    return send_from_directory("static/videos", filename)


@app.route("/audio/<filename>")
def audio(filename):
    return send_from_directory("static/audio", filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
