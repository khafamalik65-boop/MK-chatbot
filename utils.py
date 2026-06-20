import os
import uuid
import asyncio
import requests
from urllib.parse import quote
import edge_tts
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TMP_DIR = os.path.join(BASE_DIR, "tmp")
VIDEO_DIR = os.path.join(BASE_DIR, "static", "videos")
AUDIO_DIR = os.path.join(BASE_DIR, "static", "audio")


def ensure_dirs():
    os.makedirs(TMP_DIR, exist_ok=True)
    os.makedirs(VIDEO_DIR, exist_ok=True)
    os.makedirs(AUDIO_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. TEXT GENERATION (content writing, chat replies, etc.)
# ---------------------------------------------------------------------------
def generate_text(prompt):
    """Generate a plain-text response using the free Pollinations text API."""
    try:
        url = "https://text.pollinations.ai/" + quote(prompt)
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        text = resp.text.strip()
        return text if text else "Sorry, I couldn't generate a response. Please try again."
    except Exception:
        return "Sorry, the text service is temporarily unavailable. Please try again in a moment."


# ---------------------------------------------------------------------------
# 2. IMAGE GENERATION (standalone images for chat)
# ---------------------------------------------------------------------------
def generate_image_url(prompt, seed=None, width=1024, height=1024):
    """Return a direct URL to an AI-generated image (Pollinations free API)."""
    seed_part = f"&seed={seed}" if seed is not None else ""
    return (
        f"https://image.pollinations.ai/prompt/{quote(prompt)}"
        f"?width={width}&height={height}&nologo=true{seed_part}"
    )


# ---------------------------------------------------------------------------
# 3. VOICE GENERATION (standalone TTS for chat)
# ---------------------------------------------------------------------------
def generate_voice_file(text, voice):
    """Generate a standalone voiceover MP3 and return its filename."""
    filename = f"voice_{uuid.uuid4().hex}.mp3"
    audio_path = os.path.join(AUDIO_DIR, filename)

    async def _run():
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(audio_path)

    asyncio.run(_run())
    return filename


# ---------------------------------------------------------------------------
# 4. VIDEO GENERATION (script -> scenes -> images + voice -> mp4)
# ---------------------------------------------------------------------------
def generate_script(topic, num_scenes, total_seconds):
    """Generate a narration script split into scenes using the free Pollinations text API."""
    prompt = (
        f"Write a video narration script about: {topic}. "
        f"Total spoken length should be about {total_seconds} seconds. "
        f"Split it into exactly {num_scenes} short scenes. "
        f"Separate each scene with the exact marker ###. "
        f"Only output narration sentences, no titles, no numbering, no extra text."
    )

    text = ""
    try:
        url = "https://text.pollinations.ai/" + quote(prompt)
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        text = resp.text.strip()
    except Exception:
        text = ""

    scenes = [s.strip() for s in text.split("###") if s.strip()]

    if len(scenes) < num_scenes:
        scenes = []
        for i in range(num_scenes):
            scenes.append(f"{topic}. Part {i + 1} of {num_scenes}.")

    if len(scenes) > num_scenes:
        scenes = scenes[:num_scenes]
    while len(scenes) < num_scenes:
        scenes.append(f"More about {topic}.")

    return scenes


def generate_image(scene_text, topic, index):
    """Download an AI image for a video scene using the free Pollinations image API."""
    prompt = f"{topic}, {scene_text[:120]}, cinematic, high quality, 16:9"
    url = generate_image_url(prompt, seed=index, width=1280, height=720)
    image_path = os.path.join(TMP_DIR, f"img_{uuid.uuid4().hex}.jpg")
    try:
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        with open(image_path, "wb") as f:
            f.write(resp.content)
    except Exception:
        from PIL import Image

        img = Image.new("RGB", (1280, 720), color=(25, 25, 55))
        img.save(image_path)
    return image_path


def generate_speech(text, voice, index):
    """Generate voiceover audio for a video scene using free Edge TTS."""
    audio_path = os.path.join(TMP_DIR, f"audio_{uuid.uuid4().hex}.mp3")

    async def _run():
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(audio_path)

    asyncio.run(_run())
    return audio_path


def build_video(scene_files, topic):
    """Combine images + audio clips into a single MP4 video."""
    clips = []
    for image_path, audio_path in scene_files:
        audio_clip = AudioFileClip(audio_path)
        duration = max(audio_clip.duration, 1.5)

        img_clip = ImageClip(image_path).set_duration(duration)
        img_clip = img_clip.resize(height=720)
        img_clip = img_clip.set_audio(audio_clip)
        clips.append(img_clip)

    final = concatenate_videoclips(clips, method="compose")

    filename = f"mkplus_{uuid.uuid4().hex}.mp4"
    output_path = os.path.join(VIDEO_DIR, filename)
    final.write_videofile(
        output_path,
        fps=24,
        codec="libx264",
        audio_codec="aac",
        threads=2,
        preset="ultrafast",
        logger=None,
    )

    for clip in clips:
        clip.close()
    final.close()

    for image_path, audio_path in scene_files:
        for p in (image_path, audio_path):
            try:
                os.remove(p)
            except OSError:
                pass

    return output_path
