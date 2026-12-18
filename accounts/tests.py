from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from unittest.mock import patch, Mock

from accounts.models import AccountProfile, GitHubIdentity


class AccountTests(TestCase):
    def test_registration_creates_and_logs_in_user(self):
        response = self.client.post(
            "/accounts/register/",
            {
                "email": "glint-user@example.com",
                "password1": "long-test-password-482!",
                "password2": "long-test-password-482!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(email="glint-user@example.com").exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_anonymous_user_cannot_open_studio_app(self):
        response = self.client.get("/studio/app/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_authenticated_user_can_update_email(self):
        user = User.objects.create_user("owner", password="test-password")
        self.client.force_login(user)

        response = self.client.post(
            "/accounts/settings/",
            {"email": "owner@example.com"},
        )

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.email, "owner@example.com")

    def test_anonymous_user_cannot_open_account_settings(self):
        response = self.client.get("/accounts/settings/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


@override_settings(
    GITHUB_OAUTH_CLIENT_ID="client",
    GITHUB_OAUTH_CLIENT_SECRET="secret",
    GITHUB_OAUTH_REDIRECT_URI="http://localhost/accounts/github/callback/",
)
class GitHubOAuthTests(TestCase):
    def test_oauth_start_sets_state(self):
        response = self.client.get("/accounts/github/start/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("github_oauth_state", self.client.session)

    def test_invalid_oauth_state_is_rejected(self):
        response = self.client.get("/accounts/github/callback/?state=wrong&code=abc")

        self.assertEqual(response.status_code, 302)

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_existing_identity_logs_in(self, post, get):
        token = Mock()
        token.raise_for_status.return_value = None
        token.json.return_value = {"access_token": "token"}
        post.return_value = token

        user_response = Mock()
        user_response.raise_for_status.return_value = None
        user_response.json.return_value = {
            "id": 123,
            "login": "octocat",
            "avatar_url": "",
        }
        emails_response = Mock()
        emails_response.raise_for_status.return_value = None
        emails_response.json.return_value = [
            {"email": "octocat@example.com", "verified": True}
        ]
        get.side_effect = [user_response, emails_response]

        user = User.objects.create_user("octocat", email="octocat@example.com")
        AccountProfile.objects.create(user=user, email_verified=True)
        GitHubIdentity.objects.create(
            user=user,
            github_user_id="123",
            github_login="octocat",
        )
        session = self.client.session
        session["github_oauth_state"] = "valid"
        session.save()

        response = self.client.get(
            "/accounts/github/callback/?state=valid&code=abc"
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)
