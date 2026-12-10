"""Audio transcription through AssemblyAI."""

import logging
import os

import assemblyai as aai
from django.conf import settings

logger = logging.getLogger(__name__)


class TranscriptionError(Exception):
    """Raised when audio cannot be transcribed (missing key, bad file, etc.)."""


def transcribe_audio(path):
    """Transcribe a local audio file and return text plus timed segments."""
    api_key = getattr(settings, "ASSEMBLYAI_API_KEY", "") or os.getenv(
        "ASSEMBLYAI_API_KEY", ""
    )
    if not api_key:
        raise TranscriptionError(
            "ASSEMBLYAI_API_KEY is not set. Add it to your .env file to "
            "transcribe audio."
        )
    if not path or not os.path.exists(path):
        raise TranscriptionError("Audio file was not found for transcription.")

    aai.settings.api_key = api_key
    transcriber = aai.Transcriber()

    try:
        transcript = transcriber.transcribe(path)
    except Exception as exc:
        raise TranscriptionError(f"AssemblyAI transcription failed: {exc}") from exc

    error = getattr(transcript, "error", None)
    if transcript is None or error:
        raise TranscriptionError(f"AssemblyAI transcription failed: {error}")

    segments = []
    for utterance in getattr(transcript, "utterances", None) or []:
        segments.append(
            {
                "start": (utterance.start or 0) / 1000.0,
                "end": (utterance.end or 0) / 1000.0,
                "text": utterance.text,
            }
        )

    text = (transcript.text or "").strip()
    if not text and not segments:
        raise TranscriptionError("AssemblyAI returned an empty transcript.")

    return {"text": text, "segments": segments}
