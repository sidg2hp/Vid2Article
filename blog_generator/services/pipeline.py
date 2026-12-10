"""The ingest pipeline: download → transcribe → index → generate → persist."""

import logging
import re

from ..models import Article, Video
from . import ai, indexing, rag
from .media import MediaError, extract_audio, get_video_info
from .transcription import TranscriptionError, transcribe_audio

logger = logging.getLogger(__name__)

ARTICLE_SYSTEM_PROMPT = (
    "You are an experienced technology writer. Write clear, well-structured, "
    "long-form prose grounded strictly in the source material."
)


class PipelineError(Exception):
    """Raised for unrecoverable, unexpected pipeline failures."""


def _sentences(text):
    text = (text or "").strip()
    if not text:
        return []
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]


def _set_status(video, status, **updates):
    video.status = status
    for field, value in updates.items():
        setattr(video, field, value)
    fields = ["status", "updated_at", *updates.keys()]
    video.save(update_fields=fields)


def _fallback_article(title, transcript):
    sentences = _sentences(transcript)
    if not sentences:
        return f"# {title}\n\nNo transcript was available for this video."

    intro = " ".join(sentences[:3])
    paragraphs = [
        " ".join(sentences[start:start + 4])
        for start in range(3, len(sentences), 4)
    ]
    body = "\n\n".join(paragraph for paragraph in paragraphs if paragraph)
    summary = " ".join(sentences[:5])

    parts = [f"# {title}", "", intro]
    if body:
        parts.extend(["", "## Key points", "", body])
    parts.extend(["", "## Summary", "", summary])
    return "\n".join(parts)


def generate_article(video):
    """Generate a long-form Markdown article grounded in the transcript."""
    transcript = (video.transcript or "").strip()
    title = video.youtube_title or "Untitled video"
    if not transcript:
        return f"# {title}\n\nNo transcript was available for this video."

    prompt = (
        "Turn the following video transcript into a long-form, well-structured "
        "blog article written in Markdown. Include a compelling title as an H1 "
        "heading, an introduction, several sections with H2 headings, and a "
        "conclusion. Do not mention that the content came from a video. Use only "
        "information present in the transcript.\n\n"
        f"Transcript:\n{transcript}\n\nArticle:"
    )
    try:
        article = ai.client.generate(prompt, system=ARTICLE_SYSTEM_PROMPT).strip()
        if article:
            return article
    except ai.AIServiceUnavailable:
        pass
    return _fallback_article(title, transcript)


def run_ingest(video_id):
    """Run the whole ingest pipeline for a video, updating status as it goes."""
    try:
        video = Video.objects.get(pk=video_id)
    except Video.DoesNotExist:
        logger.error("Video %s disappeared before ingest started", video_id)
        return

    try:
        _set_status(video, Video.Status.DOWNLOADING)
        info = get_video_info(video.youtube_link)
        video.youtube_title = info.get("title") or video.youtube_title
        video.video_id = info.get("video_id") or video.video_id
        video.duration = info.get("duration")
        video.thumbnail_url = info.get("thumbnail_url") or video.thumbnail_url
        video.save(
            update_fields=[
                "youtube_title",
                "video_id",
                "duration",
                "thumbnail_url",
                "updated_at",
            ]
        )

        audio_path = extract_audio(video.youtube_link, video.video_id)

        _set_status(video, Video.Status.TRANSCRIBING)
        result = transcribe_audio(audio_path)
        video.transcript = result.get("text", "")
        video.transcript_segments = result.get("segments", [])
        video.save(update_fields=["transcript", "transcript_segments", "updated_at"])

        _set_status(video, Video.Status.INDEXING)
        indexing.index_video(video)

        _set_status(video, Video.Status.GENERATING)
        content = generate_article(video)
        summary = rag.summarize(video)
        Article.objects.update_or_create(
            video=video,
            defaults={
                "user": video.user,
                "title": video.youtube_title or "Untitled video",
                "content": content,
                "summary": summary,
            },
        )

        _set_status(video, Video.Status.COMPLETED, error_message="")

    except (MediaError, TranscriptionError) as exc:
        logger.warning("Ingest failed for video %s: %s", video_id, exc)
        _set_status(video, Video.Status.FAILED, error_message=str(exc))
    except Exception as exc:  # noqa: BLE001 - surface any failure to the user
        logger.exception("Unexpected ingest failure for video %s", video_id)
        _set_status(video, Video.Status.FAILED, error_message=f"Unexpected error: {exc}")
