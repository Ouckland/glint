import logging
import secrets
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordResetView
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse

from accounts.email_service import (
    BrevoEmailError,
    BrevoEmailService,
    build_absolute_url,
)
from accounts.forms import BrevoPasswordResetForm, EmailRegistrationForm
from accounts.models import AccountProfile, GitHubIdentity


User = get_user_model()
VERIFICATION_SALT = "glint-email-verification"
logger = logging.getLogger(__name__)


def _absolute_site_url(request, path):
    return build_absolute_url(path, request=request)


class BrevoPasswordResetView(PasswordResetView):
    form_class = BrevoPasswordResetForm
    success_url = "/accounts/password/reset/done/"

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except BrevoEmailError as exc:
            messages.error(self.request, exc.user_message)
            return render(
                self.request,
                "accounts/password_reset.html",
                {"form": form},
                status=503,
            )


def _unique_username(email):
    base = email.split("@", 1)[0][:140] or "glint-user"
    username = base
    suffix = 1
    while User.objects.filter(username=username).exists():
        username = f"{base}-{suffix}"
        suffix += 1
    return username


def register(request):
    if request.user.is_authenticated:
        return redirect("studio_app")

    form = EmailRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=_unique_username(email),
                    email=email,
                    password=form.cleaned_data["password1"],
                )
                AccountProfile.objects.create(user=user, email_verified=False)
                token = signing.dumps({"user_id": str(user.pk)}, salt=VERIFICATION_SALT)
                verify_path = reverse("accounts:verify_email") + f"?token={token}"
                verify_url = _absolute_site_url(request, verify_path)
                BrevoEmailService().send_verification(email, verify_url)
        except BrevoEmailError as exc:
            form.add_error(None, exc.user_message)
            return render(request, "accounts/register.html", {"form": form}, status=503)
        messages.success(request, "Check your email to verify your account.")
        return redirect("accounts:login")
    return render(request, "accounts/register.html", {"form": form})


def verify_email(request):
    token = request.GET.get("token")
    if not token:
        messages.error(request, "Verification link is invalid.")
        return redirect("accounts:login")
    try:
        payload = signing.loads(token, salt=VERIFICATION_SALT, max_age=60 * 60 * 24)
        user = User.objects.get(pk=payload["user_id"])
    except (signing.BadSignature, signing.SignatureExpired, KeyError, User.DoesNotExist):
        messages.error(request, "Verification link is invalid or expired.")
        return redirect("accounts:login")
    profile, _ = AccountProfile.objects.get_or_create(user=user)
    profile.email_verified = True
    profile.save(update_fields=["email_verified"])
    messages.success(request, "Email verified. You can now sign in.")
    return redirect("accounts:login")


def resend_verification(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        user = User.objects.filter(email__iexact=email).first()
        profile = getattr(user, "glint_profile", None)
        if user and profile and not profile.email_verified:
            token = signing.dumps({"user_id": str(user.pk)}, salt=VERIFICATION_SALT)
            verify_path = reverse("accounts:verify_email") + f"?token={token}"
            verify_url = _absolute_site_url(request, verify_path)
            try:
                BrevoEmailService().send_verification(user.email, verify_url)
            except BrevoEmailError as exc:
                messages.error(request, exc.user_message)
                return redirect("accounts:resend_verification")
        messages.success(request, "If an unverified account exists, a verification email was sent.")
        return redirect("accounts:login")
    return render(request, "accounts/resend_verification.html")


@login_required
def account_settings(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        try:
            validate_email(email)
            if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
                raise ValidationError("Email is in use.")
            request.user.email = email
            request.user.save(update_fields=["email"])
            messages.success(request, "Account settings saved.")
        except ValidationError:
            messages.error(request, "Enter an available valid email address.")
    return render(
        request,
        "accounts/settings.html",
        {
            "account": request.user,
            "github_identity": GitHubIdentity.objects.filter(user=request.user).first(),
        },
    )


def _oauth_config():
    config = (
        settings.GITHUB_OAUTH_CLIENT_ID.strip(),
        settings.GITHUB_OAUTH_CLIENT_SECRET.strip(),
        settings.GITHUB_OAUTH_REDIRECT_URI.strip(),
    )
    if not all(config):
        logger.error(
            "GitHub OAuth is missing one or more configuration values: "
            "GITHUB_OAUTH_CLIENT_ID, GITHUB_OAUTH_CLIENT_SECRET, "
            "GITHUB_OAUTH_REDIRECT_URI"
        )
        return None
    callback = urlsplit(config[2])
    if not callback.scheme or not callback.netloc:
        logger.error("GitHub OAuth redirect URI is invalid")
        return None
    if not settings.DEBUG and callback.scheme != "https":
        logger.error("GitHub OAuth redirect URI must use HTTPS in production")
        return None
    return config


def github_oauth_start(request, link=None):
    config = _oauth_config()
    if not config:
        messages.error(request, "GitHub sign-in is not configured.")
        return redirect("accounts:login")
    state = secrets.token_urlsafe(32)
    request.session["github_oauth_state"] = state
    mode = "link" if (link or request.GET.get("link") == "1") and request.user.is_authenticated else "login"
    request.session["github_oauth_mode"] = mode
    from urllib.parse import urlencode

    authorize_url = "https://github.com/login/oauth/authorize?" + urlencode(
        {
            "client_id": config[0],
            "redirect_uri": config[2],
            "scope": "read:user user:email",
            "state": state,
        }
    )
    return redirect(authorize_url)


def github_oauth_callback(request):
    state = request.GET.get("state")
    expected_state = request.session.get("github_oauth_state")
    if (
        not isinstance(state, str)
        or not isinstance(expected_state, str)
        or not secrets.compare_digest(state, expected_state)
    ):
        logger.warning("GitHub OAuth callback rejected: invalid state")
        messages.error(request, "GitHub authorization state is invalid.")
        return redirect("accounts:login")
    request.session.pop("github_oauth_state", None)
    mode = request.session.pop("github_oauth_mode", "login")
    if mode not in {"login", "link"}:
        mode = "login"
    if request.GET.get("error"):
        messages.error(request, "GitHub authorization was denied.")
        return redirect("accounts:login")
    code = request.GET.get("code")
    config = _oauth_config()
    if not code or not config:
        messages.error(request, "GitHub authorization failed.")
        return redirect("accounts:login")
    stage = "token_exchange"
    response_status = None
    try:
        token_response = requests.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": config[0],
                "client_secret": config[1],
                "code": code,
                "redirect_uri": config[2],
            },
            timeout=10,
        )
        response_status = token_response.status_code
        token_response.raise_for_status()
        token_data = token_response.json()
        if not isinstance(token_data, dict):
            raise ValueError("Invalid GitHub token response")
        access_token = token_data.get("access_token")
        if not access_token:
            raise requests.RequestException("No access token")
        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
        stage = "user_profile"
        github_response = requests.get(
            "https://api.github.com/user",
            headers=headers,
            timeout=10,
        )
        response_status = github_response.status_code
        github_response.raise_for_status()
        github_user = github_response.json()
        if not isinstance(github_user, dict):
            raise ValueError("Invalid GitHub profile response")
        stage = "user_emails"
        emails_response = requests.get(
            "https://api.github.com/user/emails",
            headers=headers,
            timeout=10,
        )
        response_status = emails_response.status_code
        emails_response.raise_for_status()
        github_emails = emails_response.json()
        if not isinstance(github_emails, list):
            raise ValueError("Invalid GitHub email response")
        verified_emails = [
            item["email"].strip().casefold()
            for item in github_emails
            if (
                isinstance(item, dict)
                and item.get("verified")
                and isinstance(item.get("email"), str)
                and item["email"].strip()
            )
        ]
        github_id_value = github_user.get("id")
        github_login = github_user.get("login")
        if github_id_value is None or not isinstance(github_login, str) or not github_login:
            raise ValueError("GitHub profile is missing required identifiers")
        github_id = str(github_id_value)
    except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
        logger.warning(
            "GitHub OAuth callback request failed: stage=%s http_status=%s "
            "exception_type=%s",
            stage,
            response_status if response_status is not None else "unavailable",
            type(exc).__name__,
        )
        if stage == "user_emails" and response_status == 403:
            messages.error(
                request,
                "GitHub has not granted Glint access to your email address. "
                "Reauthorize Glint and approve email access.",
            )
        else:
            messages.error(
                request,
                "GitHub account information could not be retrieved.",
            )
        return redirect("accounts:login")

    existing_identity = GitHubIdentity.objects.filter(github_user_id=github_id).first()
    if mode == "link":
        if not request.user.is_authenticated:
            messages.error(request, "Sign in before linking GitHub.")
            return redirect("accounts:login")
        if existing_identity and existing_identity.user_id != request.user.pk:
            messages.error(request, "This GitHub account is linked to another Glint account.")
            return redirect("accounts:settings")
        if existing_identity:
            messages.success(request, "GitHub account is already linked.")
            return redirect("accounts:settings")
        GitHubIdentity.objects.create(
            user=request.user,
            github_user_id=github_id,
            github_login=github_login,
            avatar_url=(
                github_user.get("avatar_url")
                if isinstance(github_user.get("avatar_url"), str)
                else ""
            ),
        )
        messages.success(request, "GitHub account linked.")
        return redirect("accounts:settings")

    if existing_identity:
        login(request, existing_identity.user)
        return redirect("studio_app")

    profile_email = github_user.get("email")
    email = (
        profile_email.strip()
        if isinstance(profile_email, str)
        and profile_email.strip().casefold() in verified_emails
        else next(iter(verified_emails), None)
    )
    if not email:
        messages.error(request, "GitHub did not provide a verified email.")
        return redirect("accounts:login")
    if User.objects.filter(email__iexact=email).exists():
        messages.error(
            request,
            "An account with this email already exists. Verify it if needed, sign in with email, then link GitHub in account settings.",
        )
        return redirect("accounts:login")
    with transaction.atomic():
        user = User.objects.create_user(
            username=_unique_username(email),
            email=email,
            password=None,
        )
        AccountProfile.objects.create(user=user, email_verified=True)
        GitHubIdentity.objects.create(
            user=user,
            github_user_id=github_id,
            github_login=github_login,
            avatar_url=(
                github_user.get("avatar_url")
                if isinstance(github_user.get("avatar_url"), str)
                else ""
            ),
        )
    login(request, user)
    return redirect("studio_app")


@login_required
def github_unlink(request):
    if request.method != "POST":
        return redirect("accounts:settings")
    identities = GitHubIdentity.objects.filter(user=request.user)
    if identities.count() == 0:
        return redirect("accounts:settings")
    if request.user.has_usable_password() or identities.count() > 1:
        identities.first().delete()
        messages.success(request, "GitHub account disconnected.")
    else:
        messages.error(request, "GitHub cannot be disconnected because it is your only usable sign-in.")
    return redirect("accounts:settings")
