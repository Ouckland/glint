from datetime import datetime, timezone as datetime_timezone
from email.utils import parsedate_to_datetime

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from projects.github import (
    OWNER_REPO_PATTERN,
    REPOSITORY_PATTERN,
    normalize_github_repository_url,
    parse_github_repository_url,
)


GITHUB_API_ROOT = "https://api.github.com"
REPOSITORY_CACHE_KEY = "github:repository:v1:{owner}:{repository}"
RATE_LIMIT_CACHE_KEY = "github:api:rate-limit:v1"


class GitHubRepositoryError(Exception):
    pass


class GitHubRepositoryNotFound(GitHubRepositoryError):
    pass


class GitHubConfigurationError(GitHubRepositoryError):
    pass


class GitHubAuthenticationError(GitHubRepositoryError):
    pass


class GitHubRateLimitError(GitHubRepositoryError):
    def __init__(self, retry_at=None):
        self.retry_at = retry_at
        if retry_at is None:
            message = "GitHub API rate limit reached. Please try again later."
        else:
            retry_time = retry_at.astimezone(datetime_timezone.utc).strftime(
                "%Y-%m-%d %H:%M UTC"
            )
            message = f"GitHub API rate limit reached. Try again after {retry_time}."
        super().__init__(message)


class GitHubRequestError(GitHubRepositoryError):
    pass


class GitHubRepositoryService:
    def __init__(self, token=None, timeout=None):
        configured_token = (
            token if token is not None else getattr(settings, "GITHUB_TOKEN", "")
        )
        self.token = str(configured_token or "").strip()
        self.timeout = timeout if timeout is not None else settings.GITHUB_API_TIMEOUT

    @staticmethod
    def _response_headers(response):
        return getattr(response, "headers", {}) or {}

    @classmethod
    def _retry_at(cls, headers, now):
        retry_after = headers.get("Retry-After")
        if retry_after:
            try:
                return now + timezone.timedelta(seconds=max(0, int(retry_after)))
            except (TypeError, ValueError):
                try:
                    retry_at = parsedate_to_datetime(str(retry_after))
                except (TypeError, ValueError, OverflowError):
                    retry_at = None
                if retry_at is not None:
                    if timezone.is_naive(retry_at):
                        retry_at = retry_at.replace(tzinfo=datetime_timezone.utc)
                    return retry_at

        reset = headers.get("X-RateLimit-Reset")
        if reset:
            try:
                return datetime.fromtimestamp(float(reset), tz=datetime_timezone.utc)
            except (TypeError, ValueError, OverflowError, OSError):
                return None
        return None

    @classmethod
    def _is_rate_limited(cls, response, headers):
        if response.status_code == 429:
            return True
        if response.status_code != 403:
            return False

        remaining = headers.get("X-RateLimit-Remaining")
        if str(remaining).strip() == "0" or headers.get("Retry-After"):
            return True
        try:
            payload = response.json()
        except (requests.exceptions.JSONDecodeError, ValueError):
            return False
        message = payload.get("message", "") if isinstance(payload, dict) else ""
        return isinstance(message, str) and "rate limit" in message.lower()

    @staticmethod
    def _record_rate_limit(retry_at, now):
        if retry_at is None or retry_at <= now:
            return
        timeout = max(1, int((retry_at - now).total_seconds()))
        cache.set(RATE_LIMIT_CACHE_KEY, retry_at, timeout=timeout)

    @classmethod
    def _check_rate_limit(cls, now):
        retry_at = cache.get(RATE_LIMIT_CACHE_KEY)
        if isinstance(retry_at, datetime) and retry_at > now:
            raise GitHubRateLimitError(retry_at)
        if retry_at is not None:
            cache.delete(RATE_LIMIT_CACHE_KEY)

    def get_repository(self, owner, repository, force=False):
        if (
            not OWNER_REPO_PATTERN.fullmatch(owner)
            or not REPOSITORY_PATTERN.fullmatch(repository)
        ):
            raise GitHubRepositoryError("Invalid GitHub repository components.")

        if not self.token:
            raise GitHubConfigurationError(
                "GitHub API access is not configured. Contact support."
            )

        cache_key = REPOSITORY_CACHE_KEY.format(
            owner=owner.lower(),
            repository=repository.lower(),
        )
        if not force:
            cached_metadata = cache.get(cache_key)
            if cached_metadata is not None:
                return dict(cached_metadata)

        now = timezone.now()
        self._check_rate_limit(now)
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Authorization": f"Bearer {self.token}",
        }

        try:
            response = requests.get(
                f"{GITHUB_API_ROOT}/repos/{owner}/{repository}",
                headers=headers,
                timeout=self.timeout,
            )
        except requests.Timeout as exc:
            raise GitHubRequestError("GitHub request timed out.") from exc
        except requests.RequestException as exc:
            raise GitHubRequestError("Unable to contact GitHub.") from exc

        response_headers = self._response_headers(response)
        remaining = response_headers.get("X-RateLimit-Remaining")
        retry_at = self._retry_at(response_headers, now)
        rate_limited = self._is_rate_limited(response, response_headers)
        if rate_limited:
            self._record_rate_limit(retry_at, now)
            raise GitHubRateLimitError(retry_at)
        if remaining is not None and str(remaining).strip() == "0":
            self._record_rate_limit(retry_at, now)
        elif remaining is not None:
            cache.delete(RATE_LIMIT_CACHE_KEY)

        if response.status_code == 404:
            raise GitHubRepositoryNotFound("GitHub repository not found.")
        if response.status_code == 401:
            raise GitHubAuthenticationError(
                "GitHub rejected the configured API token. Contact support."
            )
        if response.status_code == 403:
            raise GitHubRequestError(
                "GitHub denied access to repository metadata. Check token permissions."
            )
        if not response.ok:
            raise GitHubRequestError(
                f"GitHub API returned status {response.status_code}."
            )

        try:
            payload = response.json()
        except (requests.exceptions.JSONDecodeError, ValueError) as exc:
            raise GitHubRequestError("GitHub returned invalid JSON.") from exc

        if not isinstance(payload, dict):
            raise GitHubRequestError("GitHub returned an invalid response.")

        try:
            response_url = normalize_github_repository_url(payload["html_url"])
            response_owner, response_repo = parse_github_repository_url(payload["html_url"])
            metadata = {
                "name": payload["name"],
                "repository_url": response_url,
                "description": payload.get("description") or "",
                "language": payload.get("language") or "",
                "star_count": payload["stargazers_count"],
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise GitHubRequestError("GitHub returned incomplete repository metadata.") from exc

        if (
            response_owner.lower() != owner.lower()
            or response_repo.lower() != repository.lower()
        ):
            raise GitHubRequestError("GitHub returned metadata for a different repository.")

        if not isinstance(metadata["name"], str) or not isinstance(
            metadata["star_count"], int
        ):
            raise GitHubRequestError("GitHub returned invalid repository metadata.")

        cache.set(
            cache_key,
            metadata,
            timeout=max(0, int(settings.GITHUB_REPOSITORY_CACHE_TTL)),
        )
        return metadata


def synchronize_project(project, force=False, service=None):
    if not project.repository_url:
        raise GitHubRepositoryError(
            "This project has no linked GitHub repository."
        )
    refresh_minutes = settings.GITHUB_REFRESH_INTERVAL_MINUTES
    if refresh_minutes < 0:
        raise GitHubRepositoryError("GITHUB_REFRESH_INTERVAL_MINUTES cannot be negative.")

    if (
        not force
        and project.last_synced_at is not None
        and timezone.now() - project.last_synced_at
        < timezone.timedelta(minutes=refresh_minutes)
    ):
        return False

    service = service or GitHubRepositoryService()
    metadata = service.get_repository(
        project.github_owner,
        project.github_repo,
        force=force,
    )

    project.name = metadata["name"]
    project.repository_url = metadata["repository_url"]
    project.description = metadata["description"]
    project.language = metadata["language"]
    project.star_count = metadata["star_count"]
    project.last_synced_at = timezone.now()
    project.save(
        update_fields=[
            "name",
            "repository_url",
            "github_owner",
            "github_repo",
            "description",
            "language",
            "star_count",
            "last_synced_at",
            "updated_at",
        ]
    )
    return True
