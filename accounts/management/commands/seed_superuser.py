import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction


class Command(BaseCommand):
    help = "Create a superuser from DJANGO_SUPERUSER_* environment variables."

    def handle(self, *args, **options):
        User = get_user_model()
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip().lower()
        if not email:
            raise CommandError("DJANGO_SUPERUSER_EMAIL must be configured.")
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError("DJANGO_SUPERUSER_EMAIL must be a valid email address.") from exc

        existing_user = User._default_manager.filter(email__iexact=email).first()
        if existing_user:
            if not existing_user.is_superuser:
                raise CommandError(
                    "That email belongs to a non-superuser account; no changes were made."
                )
            self.stdout.write(self.style.SUCCESS("Superuser already exists; no changes made."))
            return

        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip() or email
        username_field = User._meta.get_field(User.USERNAME_FIELD)
        if len(username) > username_field.max_length:
            raise CommandError(
                "DJANGO_SUPERUSER_USERNAME exceeds the configured username length."
            )
        if User._default_manager.filter(**{User.USERNAME_FIELD: username}).exists():
            raise CommandError(
                "DJANGO_SUPERUSER_USERNAME is already in use; no changes were made."
            )

        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")
        if not password:
            raise CommandError("DJANGO_SUPERUSER_PASSWORD must be configured.")

        candidate = User(**{User.USERNAME_FIELD: username}, email=email)
        try:
            validate_password(password, user=candidate)
        except ValidationError as exc:
            raise CommandError(
                "DJANGO_SUPERUSER_PASSWORD does not meet the configured password policy."
            ) from exc

        try:
            with transaction.atomic():
                User._default_manager.create_superuser(
                    **{User.USERNAME_FIELD: username},
                    email=email,
                    password=password,
                )
        except IntegrityError as exc:
            raise CommandError(
                "A user with that username or email already exists; no changes were made."
            ) from exc

        self.stdout.write(self.style.SUCCESS("Superuser created."))
