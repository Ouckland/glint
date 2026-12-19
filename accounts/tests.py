from urllib.parse import parse_qs, urlparse
from unittest.mock import Mock, patch

import requests
from django.contrib.auth.models import User
from django.core import signing
from django.test import TestCase, override_settings

from accounts.email_service import (
    BrevoEmailError,
    BrevoEmailService,
    build_absolute_url,
)
from accounts.models import AccountProfile, GitHubIdentity


@override_settings(DEBUG=True)
class AccountTests(TestCase):
    @patch("accounts.views.BrevoEmailService.send_verification")
    def test_registration_creates_unverified_user_and_sends_email(self, send_verification):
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
        send_verification.assert_called_once()
        self.assertIn("verify-email/?token=", send_verification.call_args.args[1])

    @patch(
        "accounts.views.BrevoEmailService.send_verification",
        side_effect=[
            BrevoEmailError("provider", "Email delivery is temporarily unavailable."),
            None,
        ],
    )
    def test_registration_delivery_failure_rolls_back_and_allows_retry(self, send_verification):
        registration = {
            "email": "delivery-failed@example.com",
            "password1": "long-test-password-482!",
            "password2": "long-test-password-482!",
        }
        response = self.client.post(
            "/accounts/register/",
            registration,
        )
        self.assertEqual(response.status_code, 503)
        self.assertFalse(User.objects.filter(email="delivery-failed@example.com").exists())
        response = self.client.post("/accounts/register/", registration)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(email="delivery-failed@example.com").exists())

    @patch("accounts.views.BrevoEmailService.send_verification")
    def test_duplicate_email_is_rejected_without_second_email(self, send_verification):
        payload = {
            "email": "duplicate@example.com",
            "password1": "long-test-password-482!",
            "password2": "long-test-password-482!",
        }
        self.client.post("/accounts/register/", payload)
        response = self.client.post("/accounts/register/", payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(send_verification.call_count, 1)

    def test_verification_enables_email_login(self):
        user = User.objects.create_user(
            "verify-user",
            email="verify@example.com",
            password="long-test-password-482!",
        )
        profile = AccountProfile.objects.create(user=user, email_verified=False)
        token = signing.dumps(
            {"user_id": str(user.pk)},
            salt="glint-email-verification",
        )

        response = self.client.get(f"/accounts/verify-email/?token={token}")

        self.assertRedirects(response, "/accounts/login/")
        profile.refresh_from_db()
        self.assertTrue(profile.email_verified)
        login_response = self.client.post(
            "/accounts/login/",
            {"username": "verify@example.com", "password": "long-test-password-482!"},
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)

    def test_invalid_and_expired_verification_tokens_are_rejected(self):
        invalid = self.client.get("/accounts/verify-email/?token=not-a-token")
        self.assertRedirects(invalid, "/accounts/login/")
        with patch(
            "accounts.views.signing.loads",
            side_effect=signing.SignatureExpired("expired"),
        ):
            expired = self.client.get("/accounts/verify-email/?token=expired")
        self.assertRedirects(expired, "/accounts/login/")

    @override_settings(SITE_URL="https://glint.example")
    @patch("accounts.email_service.BrevoEmailService.send_password_reset")
    def test_password_reset_email_link_resets_password(self, send_password_reset):
        User.objects.create_user(
            "reset-user",
            email="reset@example.com",
            password="old-long-test-password-482!",
        )
        response = self.client.post(
            "/accounts/password/reset/",
            {"email": "reset@example.com"},
        )
        self.assertRedirects(response, "/accounts/password/reset/done/")
        send_password_reset.assert_called_once()
        recipient, reset_url = send_password_reset.call_args.args
        self.assertEqual(recipient, "reset@example.com")
        self.assertTrue(reset_url.startswith("https://glint.example/"))

        reset_path = urlparse(reset_url).path
        confirm = self.client.get(reset_path, follow=True)
        self.assertTrue(confirm.context["validlink"])
        complete = self.client.post(
            confirm.request["PATH_INFO"],
            {
                "new_password1": "new-long-test-password-927!",
                "new_password2": "new-long-test-password-927!",
            },
        )
        self.assertRedirects(complete, "/accounts/password/reset/complete/")
        user = User.objects.get(email="reset@example.com")
        self.assertTrue(user.check_password("new-long-test-password-927!"))

    @patch(
        "accounts.email_service.BrevoEmailService.send_password_reset",
        side_effect=BrevoEmailError("provider", "Email delivery is temporarily unavailable."),
    )
    def test_password_reset_failure_is_shown(self, send_password_reset):
        User.objects.create_user(
            "reset-fail-user",
            email="reset-fail@example.com",
            password="old-long-test-password-482!",
        )
        response = self.client.post(
            "/accounts/password/reset/",
            {"email": "reset-fail@example.com"},
        )
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "Email delivery is temporarily unavailable", status_code=503)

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
    DEBUG=True,
    BREVO_API_KEY="test-key",
    DEFAULT_FROM_EMAIL="verified@example.com",
    BREVO_SENDER_NAME="Glint",
)
class BrevoEmailServiceTests(TestCase):
    @override_settings(DEBUG=False, SITE_URL="http://localhost:8000")
    def test_production_email_links_require_https(self):
        with self.assertRaises(BrevoEmailError) as raised:
            build_absolute_url("/accounts/verify-email/")

        self.assertEqual(raised.exception.category, "configuration")

    @override_settings(DEBUG=False, SITE_URL="")
    def test_production_email_links_require_site_url(self):
        with self.assertRaises(BrevoEmailError) as raised:
            build_absolute_url("/accounts/verify-email/")

        self.assertEqual(raised.exception.category, "configuration")

    @patch("accounts.email_service.requests.post")
    def test_verification_email_uses_brevo_api(self, post):
        post.return_value.status_code = 201
        post.return_value.raise_for_status.return_value = None

        BrevoEmailService().send_verification(
            "recipient@example.com",
            "https://glint.example/accounts/verify-email/?token=test",
        )

        post.assert_called_once()
        call = post.call_args
        self.assertEqual(call.args[0], "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(call.kwargs["headers"]["api-key"], "test-key")
        self.assertEqual(call.kwargs["json"]["to"], [{"email": "recipient@example.com"}])
        self.assertIn("https://glint.example", call.kwargs["json"]["htmlContent"])

    @override_settings(BREVO_API_KEY="")
    @patch("accounts.email_service.requests.post")
    def test_missing_api_key_is_explicit_and_does_not_call_brevo(self, post):
        with self.assertRaises(BrevoEmailError) as raised:
            BrevoEmailService().send_verification(
                "recipient@example.com",
                "https://glint.example/verify",
            )
        self.assertEqual(raised.exception.category, "configuration")
        post.assert_not_called()

    @override_settings(DEFAULT_FROM_EMAIL="not-an-email")
    @patch("accounts.email_service.requests.post")
    def test_invalid_sender_is_rejected_before_request(self, post):
        with self.assertRaises(BrevoEmailError) as raised:
            BrevoEmailService().send_verification(
                "recipient@example.com",
                "https://glint.example/verify",
            )
        self.assertEqual(raised.exception.category, "sender_configuration")
        post.assert_not_called()

    @patch("accounts.email_service.requests.post")
    def test_provider_error_is_logged_without_recipient_or_api_key(self, post):
        response = Mock()
        response.status_code = 403
        response.json.return_value = {
            "code": "permission_denied",
            "message": "recipient@example.com attempted test-key",
        }
        response.raise_for_status.side_effect = requests.HTTPError(
            "Forbidden",
            response=response,
        )
        post.return_value = response

        with self.assertLogs("accounts.email_service", level="WARNING") as captured:
            with self.assertRaises(BrevoEmailError) as raised:
                BrevoEmailService().send_verification(
                    "recipient@example.com",
                    "https://glint.example/verify",
                )

        self.assertEqual(raised.exception.category, "authorization")
        self.assertIn("http_status=403", captured.output[0])
        self.assertIn("permission_denied", captured.output[0])
        self.assertNotIn("recipient@example.com", captured.output[0])
        self.assertNotIn("test-key", captured.output[0])
        self.assertNotIn("test-key", str(raised.exception))

    @patch("accounts.email_service.requests.post")
    def test_unverified_sender_response_is_classified(self, post):
        response = Mock()
        response.status_code = 400
        response.json.return_value = {
            "code": "invalid_parameter",
            "message": "sender email is not verified",
        }
        response.raise_for_status.side_effect = requests.HTTPError(
            "Bad Request",
            response=response,
        )
        post.return_value = response

        with self.assertLogs("accounts.email_service", level="WARNING"):
            with self.assertRaises(BrevoEmailError) as raised:
                BrevoEmailService().send_verification(
                    "recipient@example.com",
                    "https://glint.example/verify",
                )
        self.assertEqual(raised.exception.category, "sender")
        self.assertIn("contact support", raised.exception.user_message)

    @patch("accounts.email_service.requests.post")
    def test_rate_limit_has_retry_message(self, post):
        response = Mock()
        response.status_code = 429
        response.json.return_value = {"code": "too_many_requests", "message": "rate limit"}
        response.raise_for_status.side_effect = requests.HTTPError(
            "Too Many Requests",
            response=response,
        )
        post.return_value = response

        with self.assertLogs("accounts.email_service", level="WARNING"):
            with self.assertRaises(BrevoEmailError) as raised:
                BrevoEmailService().send_verification(
                    "recipient@example.com",
                    "https://glint.example/verify",
                )
        self.assertEqual(raised.exception.category, "rate_limit")
        self.assertIn("few minutes", raised.exception.user_message)

    @patch(
        "accounts.email_service.requests.post",
        side_effect=requests.Timeout,
    )
    def test_timeout_is_reported_without_request_details(self, post):
        with self.assertLogs("accounts.email_service", level="WARNING"):
            with self.assertRaises(BrevoEmailError) as raised:
                BrevoEmailService().send_verification(
                    "recipient@example.com",
                    "https://glint.example/verify",
                )
        self.assertEqual(raised.exception.category, "timeout")
        self.assertIn("temporarily unavailable", raised.exception.user_message)


@override_settings(
    DEBUG=True,
    GITHUB_OAUTH_CLIENT_ID="client",
    GITHUB_OAUTH_CLIENT_SECRET="secret",
    GITHUB_OAUTH_REDIRECT_URI="http://localhost/accounts/github/callback/",
)
class GitHubOAuthTests(TestCase):
    def set_callback_session(self, mode="login"):
        session = self.client.session
        session["github_oauth_state"] = "valid-state"
        session["github_oauth_mode"] = mode
        session.save()

    def set_github_responses(self, post, get, profile, emails):
        token = Mock()
        token.raise_for_status.return_value = None
        token.json.return_value = {"access_token": "access-token"}
        post.return_value = token

        profile_response = Mock()
        profile_response.raise_for_status.return_value = None
        profile_response.json.return_value = profile
        email_response = Mock()
        email_response.raise_for_status.return_value = None
        email_response.json.return_value = emails
        get.side_effect = [profile_response, email_response]

    def test_oauth_start_sets_state(self):
        response = self.client.get("/accounts/github/start/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("github_oauth_state", self.client.session)
        params = parse_qs(urlparse(response.url).query)
        self.assertEqual(
            params["redirect_uri"],
            ["http://localhost/accounts/github/callback/"],
        )
        self.assertEqual(params["scope"], ["read:user user:email"])
        self.assertEqual(params["state"], [self.client.session["github_oauth_state"]])

    @override_settings(
        DEBUG=False,
        GITHUB_OAUTH_REDIRECT_URI="http://localhost:8000/accounts/github/callback/",
    )
    def test_production_oauth_requires_https_callback(self):
        with self.assertLogs("accounts.views", level="ERROR"):
            response = self.client.get("/accounts/github/start/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/accounts/login/")

    def test_invalid_oauth_state_is_rejected(self):
        response = self.client.get("/accounts/github/callback/?state=wrong&code=abc")

        self.assertEqual(response.status_code, 302)
        self.assertFalse(GitHubIdentity.objects.exists())

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_existing_identity_logs_in(self, post, get):
        user = User.objects.create_user("octocat", email="octocat@example.com")
        AccountProfile.objects.create(user=user, email_verified=True)
        GitHubIdentity.objects.create(
            user=user,
            github_user_id="123",
            github_login="octocat",
        )
        self.set_callback_session()
        self.set_github_responses(
            post,
            get,
            {"id": 123, "login": "octocat"},
            [{"email": "octocat@example.com", "verified": True}],
        )

        response = self.client.get(
            "/accounts/github/callback/?state=valid-state&code=abc"
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))
        post.assert_called_once()

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_new_github_user_is_created_from_verified_private_email(self, post, get):
        self.set_callback_session()
        self.set_github_responses(
            post,
            get,
            {
                "id": 456,
                "login": "new-octocat",
                "email": "unverified-public@example.com",
                "avatar_url": "https://avatars.example/456.png",
            },
            [{"email": "verified-private@example.com", "verified": True}],
        )

        response = self.client.get(
            "/accounts/github/callback/?state=valid-state&code=abc"
        )

        self.assertRedirects(response, "/studio/app/")
        user = User.objects.get(email="verified-private@example.com")
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.glint_profile.email_verified)
        self.assertEqual(
            user.github_identitities.get().github_user_id,
            "456",
        )
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_existing_email_is_not_automatically_linked(self, post, get):
        user = User.objects.create_user(
            "existing-email",
            email="existing@example.com",
            password="long-test-password-482!",
        )
        AccountProfile.objects.create(user=user, email_verified=True)
        self.set_callback_session()
        self.set_github_responses(
            post,
            get,
            {"id": 789, "login": "existing-octocat", "email": "existing@example.com"},
            [{"email": "existing@example.com", "verified": True}],
        )

        response = self.client.get(
            "/accounts/github/callback/?state=valid-state&code=abc"
        )

        self.assertRedirects(response, "/accounts/login/")
        self.assertEqual(User.objects.filter(email="existing@example.com").count(), 1)
        self.assertFalse(GitHubIdentity.objects.exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_missing_or_unverified_github_email_does_not_create_user(self, post, get):
        self.set_callback_session()
        self.set_github_responses(
            post,
            get,
            {"id": 111, "login": "private-octocat", "email": None},
            [{"email": "private@example.com", "verified": False}],
        )

        response = self.client.get(
            "/accounts/github/callback/?state=valid-state&code=abc"
        )

        self.assertRedirects(response, "/accounts/login/")
        self.assertFalse(User.objects.exists())
        self.assertFalse(GitHubIdentity.objects.exists())
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(GITHUB_OAUTH_CLIENT_ID="", GITHUB_OAUTH_CLIENT_SECRET="")
    def test_missing_oauth_credentials_are_reported(self):
        response = self.client.get("/accounts/github/start/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/accounts/login/")
        login_page = self.client.get("/accounts/login/")
        self.assertContains(login_page, "not configured")

    def test_user_cancellation_returns_to_login(self):
        self.set_callback_session()

        response = self.client.get(
            "/accounts/github/callback/?state=valid-state&error=access_denied"
        )

        self.assertRedirects(response, "/accounts/login/")
        self.assertNotIn("_auth_user_id", self.client.session)

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_github_api_failure_does_not_create_user(self, post, get):
        token = Mock()
        token.status_code = 200
        token.raise_for_status.return_value = None
        token.json.return_value = {"access_token": "access-token"}
        post.return_value = token
        failed_profile = Mock()
        failed_profile.status_code = 401
        failed_profile.raise_for_status.side_effect = requests.HTTPError(
            "GitHub unavailable",
            response=failed_profile,
        )
        get.return_value = failed_profile
        self.set_callback_session()

        with self.assertLogs("accounts.views", level="WARNING") as captured:
            response = self.client.get(
                "/accounts/github/callback/?state=valid-state&code=abc"
            )

        self.assertRedirects(response, "/accounts/login/")
        self.assertFalse(User.objects.exists())
        self.assertFalse(GitHubIdentity.objects.exists())
        self.assertIn("stage=user_profile", captured.output[0])
        self.assertIn("http_status=401", captured.output[0])
        self.assertNotIn("access-token", captured.output[0])

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_email_endpoint_failure_is_identified_without_secrets(self, post, get):
        token = Mock(status_code=200)
        token.raise_for_status.return_value = None
        token.json.return_value = {"access_token": "access-token"}
        post.return_value = token

        profile = Mock(status_code=200)
        profile.raise_for_status.return_value = None
        profile.json.return_value = {"id": 789, "login": "private-octocat"}
        failed_emails = Mock(status_code=403)
        failed_emails.raise_for_status.side_effect = requests.HTTPError(
            "GitHub denied email access",
            response=failed_emails,
        )
        get.side_effect = [profile, failed_emails]
        self.set_callback_session()

        with self.assertLogs("accounts.views", level="WARNING") as captured:
            response = self.client.get(
                "/accounts/github/callback/?state=valid-state&code=abc"
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/accounts/login/")
        login_page = self.client.get(response.url)
        self.assertContains(login_page, "Reauthorize Glint")
        self.assertContains(login_page, "email access")
        self.assertIn("stage=user_emails", captured.output[0])
        self.assertIn("http_status=403", captured.output[0])
        self.assertNotIn("access-token", captured.output[0])

    @patch("accounts.views.requests.get")
    @patch("accounts.views.requests.post")
    def test_authenticated_user_can_explicitly_link_github(self, post, get):
        user = User.objects.create_user("link-owner", email="link@example.com")
        self.client.force_login(user)
        self.set_callback_session(mode="link")
        self.set_github_responses(
            post,
            get,
            {"id": 112, "login": "linked-octocat"},
            [{"email": "linked@example.com", "verified": True}],
        )

        response = self.client.get(
            "/accounts/github/callback/?state=valid-state&code=abc"
        )

        self.assertRedirects(response, "/accounts/settings/")
        self.assertEqual(
            GitHubIdentity.objects.get().user_id,
            user.pk,
        )
