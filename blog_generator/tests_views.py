from django.contrib.auth.models import User
from django.test import TestCase

from .models import Video


class ViewTests(TestCase):
    def test_dashboard_requires_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)

    def test_workspace_renders_owned_video(self):
        user = User.objects.create_user("a", password="x")
        self.client.force_login(user)
        video = Video.objects.create(
            user=user, youtube_link="https://youtu.be/abc", youtube_title="My Video"
        )
        response = self.client.get(f"/video/{video.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My Video")

    def test_workspace_404_for_non_owner(self):
        owner = User.objects.create_user("a", password="x")
        other = User.objects.create_user("b", password="x")
        video = Video.objects.create(user=owner, youtube_link="https://youtu.be/abc")
        self.client.force_login(other)
        response = self.client.get(f"/video/{video.id}/")
        self.assertEqual(response.status_code, 404)

    def test_login_and_signup_pages_render(self):
        self.assertEqual(self.client.get("/login").status_code, 200)
        self.assertEqual(self.client.get("/signup").status_code, 200)
