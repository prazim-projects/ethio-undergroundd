import json

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.authtoken.models import Token

from .models import CreativeWork, CreatorProfile, WorkComment


class WorkCommentTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="listener", password="password")
        self.other = User.objects.create_user(username="other", password="password")
        self.profile = CreatorProfile.objects.create(user=self.author, display_name="Listener")
        self.work = CreativeWork.objects.create(
            creator=self.profile, title="Release", work_type="music", file="works/release.mp3"
        )
        self.path = f"/works/{self.work.pk}/comments/"
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.author).key}"}
        self.other_auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.other).key}"}

    def post(self, body, **headers):
        return self.client.post(self.path, json.dumps({"body": body}), content_type="application/json", **headers)

    def test_public_read_and_signed_in_post(self):
        self.assertEqual(self.post("Hi").status_code, 401)
        created = self.post("  Great release!  ", **self.auth)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["comment"]["body"], "Great release!")
        self.assertEqual(created.json()["comment"]["author"], "Listener")
        self.assertTrue(created.json()["comment"]["isOwn"])
        public = self.client.get(self.path).json()
        self.assertEqual(public["total"], 1)
        self.assertFalse(public["comments"][0]["isOwn"])

    def test_validation_and_unpublished_work(self):
        for body in ("", "   ", "x" * 1001):
            self.assertEqual(self.post(body, **self.auth).status_code, 400)
        self.assertEqual(WorkComment.objects.count(), 0)
        self.work.published = False
        self.work.save()
        self.assertEqual(self.client.get(self.path).status_code, 404)
        self.assertEqual(self.post("Hidden", **self.auth).status_code, 404)

    def test_pagination_and_delete_ownership(self):
        for number in range(23):
            WorkComment.objects.create(work=self.work, author=self.author, body=f"Comment {number}")
        first = self.client.get(self.path).json()
        second = self.client.get(self.path + "?page=2").json()
        self.assertEqual(len(first["comments"]), 20)
        self.assertEqual(len(second["comments"]), 3)
        self.assertTrue(first["hasMore"])
        self.assertFalse(second["hasMore"])
        comment_id = first["comments"][0]["id"]
        path = f"{self.path}{comment_id}/"
        self.assertEqual(self.client.delete(path, **self.other_auth).status_code, 403)
        self.assertEqual(self.client.delete(path).status_code, 401)
        self.assertEqual(self.client.delete(path, **self.auth).status_code, 200)
        self.assertEqual(self.client.get(self.path).json()["total"], 22)

    def test_posting_limit_and_private_read_response(self):
        for number in range(5):
            self.assertEqual(self.post(f"Comment {number}", **self.auth).status_code, 201)
        limited = self.post("One too many", **self.auth)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(WorkComment.objects.count(), 5)
        self.assertEqual(self.client.get(self.path, **self.auth)["Cache-Control"], "no-store")
