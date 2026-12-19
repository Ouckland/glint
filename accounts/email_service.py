import logging
import re
from email.utils import parseaddr
from urllib.parse import urljoin, urlsplit

import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.template.loader import render_to_string


logger = logging.getLogger(__name__)


class BrevoEmailError(Exception):
    def __init__(self, category, user_message):
        super().__init__(user_message)
        self.category = category
        self.user_message = user_message


class BrevoEmailService:
    endpoint = "https://api.brevo.com/v3/smtp/email"

    def send(self, recipient, subject, text_body, html_template, context):
        api_key = getattr(settings, "BREVO_API_KEY", "").strip()
        if not api_key:
            logger.error("Brevo email configuration missing: BREVO_API_KEY")
            raise BrevoEmailError(
                "configuration",
                "Email delivery is not configured. Please contact support.",
            )

        configured_sender = getattr(settings, "DEFAULT_FROM_EMAIL", "").strip()
        sender_email = parseaddr(configured_sender)[1] or configured_sender
        try:
            validate_email(sender_email)
        except ValidationError as exc:
            logger.error("Brevo email configuration has an invalid DEFAULT_FROM_EMAIL")
            raise BrevoEmailError(
                "sender_configuration",
                "Email delivery is not ready yet. Please contact support.",
            ) from exc

        sender_name = getattr(settings, "BREVO_SENDER_NAME", "").strip() or "Glint"
        try:
            validate_email(recipient)
        except (ValidationError, TypeError) as exc:
            logger.warning("Brevo email rejected before request: invalid recipient format")
            raise BrevoEmailError(
                "recipient",
                "Check the email address and try again.",
            ) from exc

        payload = {
            "sender": {"name": sender_name, "email": sender_email},
            "to": [{"email": recipient}],
            "subject": subject,
            "textContent": text_body,
            "htmlContent": render_to_string(html_template, context),
        }
        timeout = getattr(settings, "BREVO_REQUEST_TIMEOUT", 10)

        try:
            response = requests.post(
                self.endpoint,
                headers={
                    "api-key": api_key,
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=timeout,
            )
        except requests.Timeout as exc:
            logger.warning("Brevo email request timed out: timeout_seconds=%s", timeout)
            raise BrevoEmailError(
                "timeout",
                "Email delivery is temporarily unavailable. Please try again.",
            ) from exc
        except requests.RequestException as exc:
            logger.warning(
                "Brevo email network failure: exception_type=%s",
                type(exc).__name__,
            )
            raise BrevoEmailError(
                "network",
                "Email delivery is temporarily unavailable. Please try again.",
            ) from exc

        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            self._raise_provider_error(response, api_key, exc)

        logger.info("Brevo accepted transactional email: http_status=%s", response.status_code)

    def send_verification(self, recipient, verification_url):
        self.send(
            recipient,
            "Verify your Glint account",
            f"Verify your Glint account: {verification_url}",
            "accounts/emails/verify_email.html",
            {"verification_url": verification_url},
        )

    def send_password_reset(self, recipient, reset_url):
        self.send(
            recipient,
            "Reset your Glint password",
            f"Reset your Glint password: {reset_url}",
            "accounts/emails/password_reset.html",
            {"reset_url": reset_url},
        )

    @staticmethod
    def _safe_provider_detail(value, api_key):
        detail = str(value or "")
        detail = re.sub(
            r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
            "[redacted-email]",
            detail,
        )
        detail = re.sub(r"https?://\S+", "[redacted-url]", detail)
        if api_key:
            detail = detail.replace(api_key, "[redacted]")
        return detail[:240]

    @classmethod
    def _raise_provider_error(cls, response, api_key, cause):
        status = response.status_code
        try:
            body = response.json()
        except (ValueError, AttributeError):
            body = {}
        if not isinstance(body, dict):
            body = {}

        code = cls._safe_provider_detail(body.get("code", "unknown"), api_key)
        message = cls._safe_provider_detail(body.get("message", ""), api_key)
        logger_message = message or "No provider message returned"
        logger.warning(
            "Brevo transactional email rejected: http_status=%s code=%s message=%s",
            status,
            code,
            logger_message,
        )

        provider_detail = f"{code} {message}".lower()
        if status in {401, 403}:
            category = "authorization"
            user_message = "Email delivery is temporarily unavailable. Please try again later."
        elif status == 429:
            category = "rate_limit"
            user_message = "Email service is busy. Please try again in a few minutes."
        elif "sender" in provider_detail:
            category = "sender"
            user_message = "Email delivery is not ready yet. Please contact support."
        elif "recipient" in provider_detail or "email address" in provider_detail:
            category = "recipient"
            user_message = "We couldn't send to that email address. Check it and try again."
        elif status >= 500:
            category = "provider"
            user_message = "Email delivery is temporarily unavailable. Please try again later."
        else:
            category = "request"
            user_message = "We couldn't send the email right now. Please try again later."

        raise BrevoEmailError(category, user_message) from cause


def build_absolute_url(path, request=None, protocol=None, domain=None):
    site_url = getattr(settings, "SITE_URL", "").strip()
    if site_url:
        parsed = urlsplit(site_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            logger.error("Email URL configuration is invalid: SITE_URL")
            raise BrevoEmailError(
                "configuration",
                "Email delivery is not configured. Please contact support.",
            )
        if not settings.DEBUG and parsed.scheme != "https":
            logger.error("Email URL configuration must use HTTPS in production")
            raise BrevoEmailError(
                "configuration",
                "Email delivery is not configured. Please contact support.",
            )
        return urljoin(site_url.rstrip("/") + "/", path.lstrip("/"))
    if not settings.DEBUG:
        logger.error("Email URL configuration is missing: SITE_URL")
        raise BrevoEmailError(
            "configuration",
            "Email delivery is not configured. Please contact support.",
        )
    if request is not None:
        return request.build_absolute_uri(path)
    if protocol in {"http", "https"} and domain:
        return f"{protocol}://{domain}{path}"
    logger.error("Email URL configuration is missing: SITE_URL and request context")
    raise BrevoEmailError(
        "configuration",
        "Email delivery is not configured. Please contact support.",
    )


