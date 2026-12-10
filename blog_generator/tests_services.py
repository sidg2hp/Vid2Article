from django.contrib.auth.models import User
from django.test import TestCase

from .models import Video
from .services import embeddings, indexing, vectorstore


class EmbeddingTests(TestCase):
    def test_hash_embedding_deterministic_and_sized(self):
        a = embeddings.hash_embedding("hello world")
        b = embeddings.hash_embedding("hello world")
        self.assertEqual(a, b)
        self.assertEqual(len(a), 384)

    def test_cosine_similarity_identical_is_one(self):
        vector = [1.0, 0.0, 0.0]
        self.assertAlmostEqual(embeddings.cosine_similarity(vector, vector), 1.0)

    def test_cosine_similarity_mismatched_dims_is_zero(self):
        self.assertEqual(embeddings.cosine_similarity([1.0], [1.0, 2.0]), 0.0)


class IndexingTests(TestCase):
    def test_chunk_text_overlap(self):
        chunks = indexing.chunk_text("a" * 100, chunk_size=40, overlap=10)
        self.assertTrue(all(len(chunk) <= 40 for chunk in chunks))
        self.assertGreater(len(chunks), 1)

    def test_short_text_single_chunk(self):
        self.assertEqual(len(indexing.chunk_text("short", chunk_size=40)), 1)

    def test_blank_text_no_chunks(self):
        self.assertEqual(indexing.chunk_text("   "), [])


class VectorStoreTests(TestCase):
    def test_search_returns_chunks(self):
        user = User.objects.create_user("a", password="x")
        video = Video.objects.create(
            user=user,
            youtube_link="https://youtu.be/abc",
            transcript="the moon is bright tonight",
        )
        count = indexing.index_video(video)
        self.assertEqual(count, 1)

        hits = vectorstore.search(video, "moon")
        self.assertTrue(hits)
        self.assertEqual(hits[0].video_id, video.id)

    def test_search_without_chunks_is_empty(self):
        user = User.objects.create_user("a", password="x")
        video = Video.objects.create(user=user, youtube_link="https://youtu.be/abc")
        self.assertEqual(vectorstore.search(video, "anything"), [])
