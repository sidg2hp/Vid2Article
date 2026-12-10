from django.contrib.auth.models import User
from django.test import TestCase

from .models import Article, TranscriptChunk, Video


class ModelTests(TestCase):
    def test_video_chunks_and_article_cascade(self):
        user = User.objects.create_user("a", password="x")
        video = Video.objects.create(user=user, youtube_link="https://youtu.be/abc")
        Article.objects.create(user=user, video=video, title="t", content="c")
        TranscriptChunk.objects.create(video=video, index=0, text="hello", embedding=[0.1])

        self.assertEqual(video.chunks.count(), 1)
        self.assertEqual(video.article.title, "t")

        video.delete()
        self.assertEqual(TranscriptChunk.objects.count(), 0)
        self.assertEqual(Article.objects.count(), 0)

    def test_video_default_status_is_queued(self):
        user = User.objects.create_user("a", password="x")
        video = Video.objects.create(user=user, youtube_link="https://youtu.be/abc")
        self.assertEqual(video.status, Video.Status.QUEUED)
        self.assertFalse(video.is_ready)
