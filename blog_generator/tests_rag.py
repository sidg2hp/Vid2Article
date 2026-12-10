from django.contrib.auth.models import User
from django.test import TestCase

from .models import Video
from .services import indexing, rag


class RagTests(TestCase):
    def setUp(self):
        user = User.objects.create_user("a", password="x")
        self.video = Video.objects.create(
            user=user,
            youtube_link="https://youtu.be/abc",
            youtube_title="Photosynthesis Explained",
            transcript=(
                "Photosynthesis converts sunlight into energy. "
                "Chlorophyll absorbs light. "
                "Plants release oxygen."
            ),
        )
        indexing.index_video(self.video)

    def test_ask_returns_answer_and_sources(self):
        result = rag.ask(self.video, "What does chlorophyll do?")
        self.assertIn("answer", result)
        self.assertIn("sources", result)
        self.assertTrue(result["answer"].strip())
        self.assertTrue(result["sources"])

    def test_quiz_structure(self):
        quiz = rag.generate_quiz(self.video, num_questions=3)
        self.assertEqual(len(quiz["questions"]), 3)
        for item in quiz["questions"]:
            self.assertIn("options", item)
            self.assertIn("answer", item)
            self.assertGreaterEqual(len(item["options"]), 2)
            self.assertGreaterEqual(item["answer"], 0)
            self.assertLess(item["answer"], len(item["options"]))

    def test_mindmap_structure(self):
        mindmap = rag.generate_mindmap(self.video)
        self.assertIn("nodes", mindmap)
        self.assertIn("edges", mindmap)
        self.assertGreaterEqual(len(mindmap["nodes"]), 1)
        self.assertEqual(mindmap["nodes"][0]["id"], "root")

    def test_summarize_nonempty(self):
        self.assertTrue(rag.summarize(self.video).strip())

    def test_ask_with_empty_transcript_is_graceful(self):
        user = User.objects.create_user("b", password="x")
        empty = Video.objects.create(user=user, youtube_link="https://youtu.be/xyz")
        result = rag.ask(empty, "What is this about?")
        self.assertTrue(result["answer"].strip())
        self.assertEqual(result["sources"], [])
