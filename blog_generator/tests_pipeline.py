from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Video
from .services import jobs, pipeline, transcription


class PipelineTests(TestCase):
    @patch("blog_generator.services.pipeline.get_video_info")
    @patch("blog_generator.services.pipeline.extract_audio")
    @patch("blog_generator.services.pipeline.transcribe_audio")
    def test_run_ingest_sets_completed(self, transcribe_mock, extract_mock, info_mock):
        user = User.objects.create_user("a", password="x")
        video = Video.objects.create(user=user, youtube_link="https://youtu.be/abc")

        info_mock.return_value = {
            "title": "T",
            "video_id": "abc",
            "duration": 60.0,
            "thumbnail_url": "",
        }
        extract_mock.return_value = "x.mp3"
        transcribe_mock.return_value = {
            "text": "The sun is bright. It warms the earth.",
            "segments": [],
        }

        pipeline.run_ingest(video.id)

        video.refresh_from_db()
        self.assertEqual(video.status, Video.Status.COMPLETED)
        self.assertEqual(video.youtube_title, "T")
        self.assertEqual(video.error_message, "")
        self.assertTrue(video.article.content)
        self.assertGreater(video.chunks.count(), 0)

    @patch("blog_generator.services.pipeline.get_video_info")
    @patch("blog_generator.services.pipeline.extract_audio")
    @patch("blog_generator.services.pipeline.transcribe_audio")
    def test_run_ingest_failure_sets_failed(self, transcribe_mock, extract_mock, info_mock):
        user = User.objects.create_user("a", password="x")
        video = Video.objects.create(user=user, youtube_link="https://youtu.be/abc")

        info_mock.return_value = {
            "title": "T",
            "video_id": "abc",
            "duration": 1.0,
            "thumbnail_url": "",
        }
        extract_mock.return_value = "x.mp3"
        transcribe_mock.side_effect = transcription.TranscriptionError("no api key")

        pipeline.run_ingest(video.id)

        video.refresh_from_db()
        self.assertEqual(video.status, Video.Status.FAILED)
        self.assertIn("no api key", video.error_message)


class JobsTests(TestCase):
    def test_start_ingest_submits_to_pipeline(self):
        with patch.object(jobs, "pipeline") as pipeline_mock:
            future = jobs.start_ingest(123)
            future.result(timeout=5)
        pipeline_mock.run_ingest.assert_called_once_with(123)
