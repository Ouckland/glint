import requests
from django.conf import settings
from django.utils import timezone

from projects.github import (
    OWNER_REPO_PATTERN,
    REPOSITORY_PATTERN,
    normalize_github_repository_url,
    parse_github_repository_url,
)


GITHUB_API_ROOT = "https://api.github.com"


class GitHubRepositoryError(Exception):
    pass


class GitHubRepositoryNotFound(GitHubRepositoryError):
    pass


class GitHubRateLimitError(GitHubRepositoryError):
    pass


class GitHubRequestError(GitHubRepositoryError):
    pass

class GitHubRepositoryService:
    def __init__(self, token=None, timeout=None):
        self.token = token if token is not None else getattr(settings, "GITHUB_TOKEN", "")
        self.timeout = timeout if timeout is not None else settings.GITHUB_API_TIMEOUT

    def get_repository(self, owner, repository):
        if (
            not OWNER_REPO_PATTERN.fullmatch(owner)
            or not REPOSITORY_PATTERN.fullmatch(repository)
        ):
            raise GitHubRepositoryError("Invalid GitHub repository components.")

        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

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

        if response.status_code == 404:
            raise GitHubRepositoryNotFound("GitHub repository not found.")
        if response.status_code == 403:
            raise GitHubRateLimitError("GitHub API rate limit exceeded.")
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

        return metadata


def synchronize_project(project, force=False, service=None):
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
    metadata = service.get_repository(project.github_owner, project.github_repo)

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
