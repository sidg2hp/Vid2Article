"""YouTube metadata lookup and audio extraction via yt-dlp + FFmpeg."""

import logging
import re
from pathlib import Path

import yt_dlp
from django.conf import settings

logger = logging.getLogger(__name__)

_YT_URL_RE = re.compile(
    r"^https?://(www\.|m\.|music\.)?"
    r"(youtube\.com|youtu\.be|youtube-nocookie\.com)/",
    re.IGNORECASE,
)


class MediaError(Exception):
    """Raised when a video cannot be read or its audio cannot be extracted."""


def is_valid_youtube_url(url):
    return bool(_YT_URL_RE.match((url or "").strip()))


def _base_options():
    options = {"quiet": True, "no_warnings": True}
    ffmpeg_path = getattr(settings, "FFMPEG_PATH", "")
    if ffmpeg_path:
        options["ffmpeg_location"] = ffmpeg_path
    return options


def get_video_info(url):
    """Return title/id/duration/thumbnail for a YouTube URL."""
    url = (url or "").strip()
    if not is_valid_youtube_url(url):
        raise MediaError("Please provide a valid YouTube URL.")

    options = _base_options()
    options["skip_download"] = True
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:  # yt-dlp raises many exception types
        raise MediaError(f"Could not read that YouTube video: {exc}") from exc

    if not info:
        raise MediaError("Could not read that YouTube video.")

    return {
        "title": info.get("title") or "Untitled video",
        "video_id": info.get("id") or "",
        "duration": info.get("duration"),
        "thumbnail_url": info.get("thumbnail") or "",
    }


def extract_audio(url, video_id):
    """Download the best audio stream and convert it to an mp3 file."""
    url = (url or "").strip()
    if not is_valid_youtube_url(url):
        raise MediaError("Please provide a valid YouTube URL.")

    audio_dir = Path(settings.MEDIA_ROOT) / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    stem = video_id or "audio"
    target = audio_dir / f"{stem}.mp3"

    options = _base_options()
    options.update(
        {
            "format": "bestaudio/best",
            "outtmpl": str(audio_dir / f"{stem}.%(ext)s"),
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "128",
                }
            ],
        }
    )

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.extract_info(url, download=True)
    except Exception as exc:
        raise MediaError(f"Could not download audio: {exc}") from exc

    if not target.exists():
        raise MediaError("Audio download did not produce a playable file.")
    return str(target)
