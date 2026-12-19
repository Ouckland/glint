import os
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase


class SeedSuperuserCommandTests(TestCase):
    def command_environment(self, **overrides):
        values = {
            "DJANGO_SUPERUSER_EMAIL": "owner@example.com",
            "DJANGO_SUPERUSER_USERNAME": "glint-admin",
            "DJANGO_SUPERUSER_PASSWORD": "A-strong-unrelated-password-739!",
        }
        values.update(overrides)
        return patch.dict(os.environ, values, clear=False)

    def test_creates_superuser_and_is_idempotent(self):
        with self.command_environment():
            call_command("seed_superuser", verbosity=0)
            user = User.objects.get(email="owner@example.com")
            self.assertTrue(user.is_staff)
            self.assertTrue(user.is_superuser)
            self.assertTrue(user.check_password("A-strong-unrelated-password-739!"))

            with self.command_environment(
                DJANGO_SUPERUSER_PASSWORD="A-different-password-246!"
            ):
                call_command("seed_superuser", verbosity=0)

        user.refresh_from_db()
        self.assertTrue(user.check_password("A-strong-unrelated-password-739!"))

    def test_requires_email_and_password(self):
        with patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_EMAIL": "",
                "DJANGO_SUPERUSER_PASSWORD": "",
            },
            clear=False,
        ):
            with self.assertRaisesMessage(CommandError, "DJANGO_SUPERUSER_EMAIL"):
                call_command("seed_superuser", verbosity=0)

        with self.command_environment(DJANGO_SUPERUSER_PASSWORD=""):
            with self.assertRaisesMessage(CommandError, "DJANGO_SUPERUSER_PASSWORD"):
                call_command("seed_superuser", verbosity=0)

    def test_does_not_promote_existing_regular_user(self):
        user = User.objects.create_user(
            username="existing",
            email="owner@example.com",
            password="A-strong-unrelated-password-739!",
        )

        with self.command_environment():
            with self.assertRaisesMessage(CommandError, "no changes were made"):
                call_command("seed_superuser", verbosity=0)

        user.refresh_from_db()
        self.assertFalse(user.is_superuser)

    def test_rejects_weak_password(self):
        with self.command_environment(DJANGO_SUPERUSER_PASSWORD="password"):
            with self.assertRaisesMessage(CommandError, "password policy"):
                call_command("seed_superuser", verbosity=0)
