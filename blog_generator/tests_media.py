from django.test import TestCase, override_settings

from .services import media, transcription


class MediaTests(TestCase):
    def test_bad_url_raises_media_error(self):
        with self.assertRaises(media.MediaError):
            media.get_video_info("not a url")

    def test_valid_youtube_urls(self):
        self.assertTrue(media.is_valid_youtube_url("https://www.youtube.com/watch?v=abc"))
        self.assertTrue(media.is_valid_youtube_url("https://youtu.be/abc"))
        self.assertFalse(media.is_valid_youtube_url("https://example.com/video"))


@override_settings(ASSEMBLYAI_API_KEY="")
class TranscriptionTests(TestCase):
    def test_missing_key_raises_clear_error(self):
        with self.assertRaises(transcription.TranscriptionError):
            transcription.transcribe_audio("nope.mp3")
