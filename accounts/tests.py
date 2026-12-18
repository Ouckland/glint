from django.contrib.auth.models import User
from django.test import TestCase


class AccountTests(TestCase):
    def test_registration_creates_and_logs_in_user(self):
        response = self.client.post(
            "/accounts/register/",
            {
                "username": "glint-user",
                "password1": "long-test-password-482!",
                "password2": "long-test-password-482!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="glint-user").exists())
        self.assertIn("_auth_user_id", self.client.session)

    def test_anonymous_user_cannot_open_studio_app(self):
        response = self.client.get("/studio/app/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
