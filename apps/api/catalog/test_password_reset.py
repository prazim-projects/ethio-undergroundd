import json
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.authtoken.models import Token

from .models import CreatorProfile


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="Underground <noreply@example.test>",
    FRONTEND_URL="https://music.example.test",
    PASSWORD_RESET_TIMEOUT=3600,
)
class PasswordResetTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("creator", "creator@example.test", "OldPassphrase!476")
        CreatorProfile.objects.create(user=self.user, display_name="Creator")

    def tearDown(self):
        cache.clear()

    def post(self, path, data, **extra):
        return self.client.post(path, json.dumps(data), content_type="application/json", **extra)

    def credentials(self):
        return {"uid": urlsafe_base64_encode(force_bytes(self.user.pk)), "token": default_token_generator.make_token(self.user)}

    def reset(self, credentials=None, password="FreshPassphrase!937", confirmation=None):
        return self.post("/auth/reset-password/", {
            **(self.credentials() if credentials is None else credentials),
            "password": password, "confirmPassword": password if confirmation is None else confirmation,
        })

    def test_recovery_email_to_successful_login_and_token_revocation(self):
        old_token = Token.objects.create(user=self.user).key
        response = self.post("/auth/forgot-password/", {"email": " CREATOR@EXAMPLE.TEST "}, HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotIn("token", response.json())
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [self.user.email])
        self.assertEqual(email.from_email, "Underground <noreply@example.test>")
        link = next(line for line in email.body.splitlines() if line.startswith("https://"))
        parsed = urlsplit(link)
        self.assertEqual(parsed.netloc, "music.example.test")
        self.assertEqual(parsed.path, "/reset-password")
        self.assertEqual(parsed.query, "")
        values = {key: value[0] for key, value in parse_qs(parsed.fragment).items()}
        self.assertEqual(self.reset(values).status_code, 200)
        self.assertEqual(self.reset(values).status_code, 400)
        self.assertEqual(self.client.get("/auth/profile/", HTTP_AUTHORIZATION=f"Token {old_token}").status_code, 401)
        self.assertEqual(self.post("/auth/sign-in/", {"identifier": self.user.email, "password": "OldPassphrase!476"}).status_code, 401)
        signed_in = self.post("/auth/sign-in/", {"identifier": self.user.email, "password": "FreshPassphrase!937"})
        self.assertEqual(signed_in.status_code, 200)
        self.assertNotEqual(signed_in.json()["token"], old_token)

    def test_unknown_inactive_and_external_only_accounts_get_same_response(self):
        inactive = User.objects.create_user("inactive", "inactive@example.test", "Password!234", is_active=False)
        external = User.objects.create_user("external", "external@example.test", password=None)
        expected = self.post("/auth/forgot-password/", {"email": self.user.email}).json()
        for email in ("unknown@example.test", inactive.email, external.email):
            response = self.post("/auth/forgot-password/", {"email": email})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), expected)
        self.assertEqual(len(mail.outbox), 1)

    def test_duplicate_requests_across_addresses_send_one_email(self):
        for ip in ("192.0.2.1", "192.0.2.2"):
            self.assertEqual(self.post("/auth/forgot-password/", {"email": self.user.email}, REMOTE_ADDR=ip).status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_delivery_failure_does_not_disclose_account_or_secret(self):
        with patch("catalog.password_reset.send_mail", side_effect=OSError("SMTP unavailable")), self.assertLogs("catalog.password_reset", level="ERROR") as logs:
            known = self.post("/auth/forgot-password/", {"email": self.user.email})
        unknown = self.post("/auth/forgot-password/", {"email": "unknown@example.test"})
        self.assertEqual(known.status_code, 200)
        self.assertEqual(known.json(), unknown.json())
        self.assertNotIn(self.user.email, "".join(logs.output))

    def test_forgot_rate_limit_applies_to_unknown_addresses(self):
        for _ in range(5):
            self.assertEqual(self.post("/auth/forgot-password/", {"email": "unknown@example.test"}).status_code, 200)
        limited = self.post("/auth/forgot-password/", {"email": self.user.email})
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited["Retry-After"], "600")

    def test_reset_rate_limit(self):
        for _ in range(20):
            self.assertEqual(self.reset({"uid": "invalid", "token": "invalid"}).status_code, 400)
        self.assertEqual(self.reset().status_code, 429)

    def test_expired_tampered_wrong_user_and_inactive_links(self):
        valid = self.credentials()
        future = default_token_generator._now() + timedelta(seconds=3601)
        with patch.object(default_token_generator, "_now", return_value=future):
            self.assertEqual(self.reset(valid).status_code, 400)
        self.assertEqual(self.reset({**valid, "token": valid["token"] + "x"}).status_code, 400)
        other = User.objects.create_user("other", "other@example.test", "OtherPassphrase!476")
        self.assertEqual(self.reset({**valid, "uid": urlsafe_base64_encode(force_bytes(other.pk))}).status_code, 400)
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.reset(valid).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("OldPassphrase!476"))

    def test_validation_does_not_consume_valid_link_or_change_password(self):
        valid = self.credentials()
        for password, confirmation in (("short", "short"), ("123456789", "123456789"), ("FreshPassphrase!937", "DifferentPassphrase!937")):
            response = self.reset(valid, password, confirmation)
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.json())
        self.assertEqual(self.reset(valid).status_code, 200)

    def test_existing_django_session_is_invalidated(self):
        self.client.force_login(self.user)
        self.user.refresh_from_db()  # force_login updates last_login used by the token hash.
        self.assertEqual(self.reset().status_code, 200)
        response = self.post("/graphql/", {"query": "{ currentCreator { id } }"})
        self.assertIsNone(response.json()["data"]["currentCreator"])

    def test_malformed_payloads_and_methods_are_rejected(self):
        for path in ("/auth/forgot-password/", "/auth/reset-password/"):
            self.assertEqual(self.client.get(path).status_code, 405)
            self.assertEqual(self.client.post(path, "{", content_type="application/json").status_code, 400)
            for payload in ([], None, {"email": []}):
                self.assertEqual(self.post(path, payload).status_code, 400)
        cache.clear()
        for credentials in ({"uid": [], "token": {}}, {"uid": "x" * 129, "token": "bad"}, {"uid": "_w", "token": "bad"}, {"uid": "", "token": ""}):
            self.assertEqual(self.reset(credentials).status_code, 400)

    def test_recovery_works_without_csrf_cookie_or_authentication(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post("/auth/forgot-password/", json.dumps({"email": self.user.email}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        response = client.post("/auth/reset-password/", json.dumps({**self.credentials(), "password": "FreshPassphrase!937", "confirmPassword": "FreshPassphrase!937"}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
