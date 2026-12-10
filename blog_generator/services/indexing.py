"""Chunk a transcript and persist it as embedded, retrievable rows."""

from django.conf import settings

from ..models import TranscriptChunk
from . import embeddings

DEFAULT_CHUNK_SIZE = 1800
DEFAULT_OVERLAP = 270


def chunk_text(text, chunk_size=DEFAULT_CHUNK_SIZE, overlap=DEFAULT_OVERLAP):
    """Split text into overlapping character windows.

    Short text yields a single chunk. Blank text yields an empty list.
    """
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    step = max(1, chunk_size - overlap)
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start += step
    return chunks


def _estimate_time(video, start_char, end_char, total_chars):
    """Approximate start/end seconds from a character offset and duration."""
    duration = video.duration or 0
    if not duration or not total_chars:
        return None, None
    start = round((start_char / total_chars) * duration, 2)
    end = round((end_char / total_chars) * duration, 2)
    return start, end


def index_video(video, chunk_size=DEFAULT_CHUNK_SIZE, overlap=DEFAULT_OVERLAP):
    """(Re)build the embedding index for ``video`` and return the chunk count."""
    chunks = chunk_text(video.transcript, chunk_size=chunk_size, overlap=overlap)
    video.chunks.all().delete()
    if not chunks:
        return 0

    vectors = embeddings.embed_texts(chunks)
    total_chars = max(1, len(video.transcript))
    step = max(1, chunk_size - overlap)

    rows = []
    for position, (text, vector) in enumerate(zip(chunks, vectors)):
        start_char = position * step
        end_char = min(start_char + len(text), total_chars)
        start, end = _estimate_time(video, start_char, end_char, total_chars)
        rows.append(
            TranscriptChunk(
                video=video,
                index=position,
                text=text,
                start=start,
                end=end,
                embedding=vector,
            )
        )

    TranscriptChunk.objects.bulk_create(rows)
    return len(rows)
