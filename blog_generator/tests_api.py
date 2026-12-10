import json
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Article, TranscriptChunk, Video
from .services import indexing


class ApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("a", password="x")
        self.client.force_login(self.user)

    def test_create_video_requires_link(self):
        response = self.client.post(
            "/api/videos/", data="{}", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_create_video_rejects_invalid_url(self):
        response = self.client.post(
            "/api/videos/",
            data=json.dumps({"link": "not-a-url"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    @patch("blog_generator.api.jobs.start_ingest")
    def test_create_valid_video(self, start_ingest):
        response = self.client.post(
            "/api/videos/",
            data=json.dumps({"link": "https://youtu.be/abc"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        start_ingest.assert_called_once()

    def test_anon_gets_redirect(self):
        self.client.logout()
        response = self.client.get("/api/videos/")
        self.assertEqual(response.status_code, 302)

    def test_non_owner_404(self):
        video = Video.objects.create(
            user=self.user, youtube_link="https://youtu.be/abc", transcript="hello world"
        )
        other = User.objects.create_user("b", password="x")
        self.client.force_login(other)
        response = self.client.get(f"/api/videos/{video.id}/")
        self.assertEqual(response.status_code, 404)

    def test_video_list_only_returns_own_videos(self):
        other = User.objects.create_user("b", password="x")
        Video.objects.create(user=self.user, youtube_link="https://youtu.be/mine")
        Video.objects.create(user=other, youtube_link="https://youtu.be/theirs")
        response = self.client.get("/api/videos/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["videos"]), 1)

    def test_ask_requires_question(self):
        video = Video.objects.create(
            user=self.user, youtube_link="https://youtu.be/abc", transcript="hello world"
        )
        response = self.client.post(
            f"/api/videos/{video.id}/ask/",
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_ask_returns_grounded_answer(self):
        video = Video.objects.create(
            user=self.user,
            youtube_link="https://youtu.be/abc",
            youtube_title="Exam",
            transcript="The sun is a star. It warms the earth.",
        )
        indexing.index_video(video)
        response = self.client.post(
            f"/api/videos/{video.id}/ask/",
            data=json.dumps({"question": "What is the sun?"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("answer", payload)
        self.assertTrue(payload["sources"])

    def test_summarize_returns_summary(self):
        video = Video.objects.create(
            user=self.user,
            youtube_link="https://youtu.be/abc",
            transcript="The sun is a star. It warms the earth.",
        )
        Article.objects.create(user=self.user, video=video, title="Exam", content="body")
        indexing.index_video(video)
        response = self.client.post(f"/api/videos/{video.id}/summarize/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["summary"].strip())

    def test_quiz_and_mindmap_endpoints(self):
        video = Video.objects.create(
            user=self.user,
            youtube_link="https://youtu.be/abc",
            transcript="The sun is a star. It warms the earth. Plants need light.",
        )
        indexing.index_video(video)
        quiz_response = self.client.post(
            f"/api/videos/{video.id}/quiz/",
            data=json.dumps({"num_questions": 2}),
            content_type="application/json",
        )
        self.assertEqual(quiz_response.status_code, 200)
        self.assertIn("quiz", quiz_response.json())

        mindmap_response = self.client.post(f"/api/videos/{video.id}/mindmap/")
        self.assertEqual(mindmap_response.status_code, 200)
        self.assertIn("mindmap", mindmap_response.json())

    def test_article_patch_updates_content(self):
        video = Video.objects.create(user=self.user, youtube_link="https://youtu.be/abc")
        article = Article.objects.create(
            user=self.user, video=video, title="Old", content="old body"
        )
        response = self.client.patch(
            f"/api/articles/{article.id}/",
            data=json.dumps({"title": "New", "content": "new body"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        article.refresh_from_db()
        self.assertEqual(article.title, "New")
        self.assertEqual(article.content, "new body")

    def test_delete_video_removes_chunks(self):
        video = Video.objects.create(
            user=self.user, youtube_link="https://youtu.be/abc", transcript="hello world"
        )
        indexing.index_video(video)
        Article.objects.create(user=self.user, video=video, title="t", content="c")
        response = self.client.delete(f"/api/videos/{video.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Video.objects.count(), 0)
        self.assertEqual(TranscriptChunk.objects.count(), 0)
        self.assertEqual(Article.objects.count(), 0)

    def test_search_finds_matching_chunk(self):
        video = Video.objects.create(
            user=self.user,
            youtube_link="https://youtu.be/abc",
            youtube_title="Astronomy",
            transcript="The moon orbits the earth every month.",
            status=Video.Status.COMPLETED,
        )
        indexing.index_video(video)
        response = self.client.get("/api/search/?q=moon")
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertTrue(results)
        self.assertEqual(results[0]["video_id"], video.id)
