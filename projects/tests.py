from unittest.mock import Mock, patch

import requests
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.utils import timezone

from projects.github import normalize_github_repository_url, parse_github_repository_url
from projects.models import Project
from projects.services.github import (
    GitHubAuthenticationError,
    GitHubConfigurationError,
    GitHubRateLimitError,
    GitHubRepositoryNotFound,
    GitHubRepositoryService,
    GitHubRequestError,
    synchronize_project,
)


class GitHubUrlTests(TestCase):
    def test_normalizes_trailing_slash_git_suffix_and_case(self):
        self.assertEqual(
            normalize_github_repository_url(
                "https://www.github.com/Example/Widget.git/"
            ),
            "https://github.com/example/widget",
        )

    def test_rejects_non_github_and_malformed_urls(self):
        for url in (
            "https://example.com/owner/repo",
            "https://github.com/owner",
            "https://github.com/owner/repo/issues",
            "ftp://github.com/owner/repo",
            "https://github.com/owner/repo?tab=readme",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    parse_github_repository_url(url)


class ProjectModelTests(TestCase):
    def project(self, slug="example-widget"):
        return Project(
            name="Example",
            slug=slug,
            repository_url="https://github.com/Example/Widget.git",
        )

    def test_save_normalizes_github_fields(self):
        project = self.project()
        project.save()

        self.assertEqual(project.repository_url, "https://github.com/example/widget")
        self.assertEqual(project.github_owner, "example")
        self.assertEqual(project.github_repo, "widget")

    def test_duplicate_normalized_repository_is_rejected(self):
        self.project().save()
        duplicate = self.project(slug="another-widget")
        duplicate.repository_url = "https://github.com/example/widget/"
        with self.assertRaises(IntegrityError):
            duplicate.save()

    def test_invalid_repository_is_rejected(self):
        project = self.project()
        project.repository_url = "https://example.com/owner/repo"
        with self.assertRaises(ValidationError):
            project.save()

    def test_same_owner_cannot_register_duplicate_repository(self):
        user = User.objects.create_user("owner", password="test-password")
        first = self.project(slug="owned-first")
        first.owner = user
        first.save()
        duplicate = self.project(slug="owned-duplicate")
        duplicate.owner = user
        duplicate.repository_url = "https://github.com/example/widget/"

        with self.assertRaises(IntegrityError):
            duplicate.save()

    def test_different_owners_can_register_same_repository(self):
        first_user = User.objects.create_user("first-owner", password="test-password")
        second_user = User.objects.create_user("second-owner", password="test-password")
        first = self.project(slug="first-owner-project")
        first.owner = first_user
        first.save()
        second = self.project(slug="second-owner-project")
        second.owner = second_user
        second.save()

        self.assertEqual(Project.objects.filter(github_owner="example", github_repo="widget").count(), 2)


class ProjectCreationTests(TestCase):
    def test_owner_can_create_project_without_github_repository(self):
        user = User.objects.create_user("independent-maker", password="test-password")
        self.client.force_login(user)

        response = self.client.post(
            "/studio/app/projects/add/",
            {"name": "Independent project", "repository_url": ""},
        )

        project = Project.objects.get(owner=user)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(project.name, "Independent project")
        self.assertEqual(project.repository_url, "")
        self.assertEqual(project.github_owner, "")
        self.assertEqual(project.github_repo, "")


@override_settings(GITHUB_TOKEN="test-token", GITHUB_REPOSITORY_CACHE_TTL=300)
class GitHubRepositoryServiceTests(TestCase):
    def setUp(self):
        cache.clear()

    def response(self, status=200, payload=None, headers=None):
        response = Mock()
        response.status_code = status
        response.ok = 200 <= status < 400
        response.headers = headers or {}
        response.json.return_value = payload
        return response

    @patch("projects.services.github.requests.get")
    def test_fetches_repository_metadata(self, get):
        get.return_value = self.response(
            payload={
                "name": "Widget",
                "html_url": "https://github.com/example/widget",
                "description": "Test widget",
                "language": "Python",
                "stargazers_count": 42,
            }
        )

        metadata = GitHubRepositoryService().get_repository("example", "widget")

        self.assertEqual(metadata["star_count"], 42)
        self.assertEqual(metadata["repository_url"], "https://github.com/example/widget")
        get.assert_called_once()
        self.assertIn("repos/example/widget", get.call_args.args[0])
        self.assertEqual(
            get.call_args.kwargs["headers"]["Authorization"],
            "Bearer test-token",
        )

    @patch("projects.services.github.requests.get")
    def test_repository_metadata_is_cached(self, get):
        get.return_value = self.response(
            payload={
                "name": "Widget",
                "html_url": "https://github.com/example/widget",
                "description": "Test widget",
                "language": "Python",
                "stargazers_count": 42,
            }
        )
        service = GitHubRepositoryService()

        first = service.get_repository("Example", "Widget")
        second = service.get_repository("example", "widget")

        self.assertEqual(first, second)
        self.assertIsNot(first, second)
        get.assert_called_once()

    @override_settings(GITHUB_TOKEN="")
    @patch("projects.services.github.requests.get")
    def test_missing_token_does_not_make_anonymous_request(self, get):
        with self.assertRaises(GitHubConfigurationError):
            GitHubRepositoryService().get_repository("example", "widget")

        get.assert_not_called()

    @patch("projects.services.github.requests.get")
    def test_invalid_token_is_reported_without_exposing_it(self, get):
        get.return_value = self.response(status=401)

        with self.assertRaises(GitHubAuthenticationError) as raised:
            GitHubRepositoryService().get_repository("example", "widget")

        self.assertNotIn("test-token", str(raised.exception))

    @patch("projects.services.github.requests.get")
    def test_404_is_reported(self, get):
        get.return_value = self.response(status=404)
        with self.assertRaises(GitHubRepositoryNotFound):
            GitHubRepositoryService().get_repository("example", "missing")

    @patch("projects.services.github.requests.get")
    def test_rate_limit_is_reported(self, get):
        reset_at = timezone.now() + timezone.timedelta(minutes=2)
        get.return_value = self.response(
            status=403,
            payload={"message": "API rate limit exceeded"},
            headers={
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(reset_at.timestamp())),
            },
        )
        with self.assertRaises(GitHubRateLimitError) as raised:
            GitHubRepositoryService().get_repository("example", "widget")
        self.assertIsNotNone(raised.exception.retry_at)
        self.assertIn("Try again after", str(raised.exception))

    @patch("projects.services.github.requests.get")
    def test_rate_limit_blocks_requests_until_reset_then_retries(self, get):
        start = timezone.now()
        reset_at = start + timezone.timedelta(seconds=60)
        limited = self.response(
            status=403,
            payload={"message": "API rate limit exceeded"},
            headers={
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(reset_at.timestamp())),
            },
        )
        success = self.response(
            payload={
                "name": "Widget",
                "html_url": "https://github.com/example/widget",
                "description": "",
                "language": "",
                "stargazers_count": 1,
            }
        )
        get.side_effect = [limited, success]
        service = GitHubRepositoryService()

        with patch("projects.services.github.timezone.now", return_value=start):
            with self.assertRaises(GitHubRateLimitError):
                service.get_repository("example", "widget")
            with self.assertRaises(GitHubRateLimitError) as raised:
                service.get_repository("example", "other-widget")
            self.assertIsNotNone(raised.exception.retry_at)
            get.assert_called_once()

        with patch(
            "projects.services.github.timezone.now",
            return_value=reset_at + timezone.timedelta(seconds=1),
        ):
            metadata = service.get_repository("example", "widget")

        self.assertEqual(metadata["star_count"], 1)
        self.assertEqual(get.call_count, 2)

    @patch("projects.services.github.requests.get")
    def test_zero_remaining_on_successful_response_blocks_later_lookups(self, get):
        reset_at = timezone.now() + timezone.timedelta(minutes=2)
        get.return_value = self.response(
            payload={
                "name": "Widget",
                "html_url": "https://github.com/example/widget",
                "description": "",
                "language": "",
                "stargazers_count": 1,
            },
            headers={
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(reset_at.timestamp())),
            },
        )
        service = GitHubRepositoryService()

        service.get_repository("example", "widget")
        with self.assertRaises(GitHubRateLimitError):
            service.get_repository("example", "another-widget")

        get.assert_called_once()

    @patch("projects.services.github.requests.get")
    def test_429_uses_retry_after_header(self, get):
        get.return_value = self.response(
            status=429,
            headers={"Retry-After": "45"},
        )

        with self.assertRaises(GitHubRateLimitError) as raised:
            GitHubRepositoryService().get_repository("example", "widget")

        self.assertGreater(
            (raised.exception.retry_at - timezone.now()).total_seconds(),
            0,
        )

    @patch("projects.services.github.requests.get")
    def test_forbidden_without_rate_limit_is_not_mislabeled(self, get):
        get.return_value = self.response(
            status=403,
            payload={"message": "Resource not accessible by integration"},
            headers={"X-RateLimit-Remaining": "10"},
        )

        with self.assertRaises(GitHubRequestError) as raised:
            GitHubRepositoryService().get_repository("example", "widget")

        self.assertNotIsInstance(raised.exception, GitHubRateLimitError)

    @patch("projects.services.github.requests.get")
    def test_force_bypasses_metadata_cache(self, get):
        get.return_value = self.response(
            payload={
                "name": "Widget",
                "html_url": "https://github.com/example/widget",
                "description": "",
                "language": "",
                "stargazers_count": 1,
            }
        )
        service = GitHubRepositoryService()

        service.get_repository("example", "widget")
        service.get_repository("example", "widget", force=True)

        self.assertEqual(get.call_count, 2)

    @patch("projects.services.github.requests.get")
    def test_timeout_is_reported(self, get):
        get.side_effect = requests.Timeout()
        with self.assertRaises(GitHubRequestError):
            GitHubRepositoryService().get_repository("example", "widget")

    @patch("projects.services.github.requests.get")
    def test_network_failure_is_reported(self, get):
        get.side_effect = requests.ConnectionError()
        with self.assertRaises(GitHubRequestError):
            GitHubRepositoryService().get_repository("example", "widget")

    @patch("projects.services.github.requests.get")
    def test_non_matching_github_metadata_is_rejected(self, get):
        get.return_value = self.response(
            payload={
                "name": "Other",
                "html_url": "https://github.com/other/repo",
                "description": "",
                "language": "",
                "stargazers_count": 1,
            }
        )
        with self.assertRaises(GitHubRequestError):
            GitHubRepositoryService().get_repository("example", "widget")


@override_settings(GITHUB_REFRESH_INTERVAL_MINUTES=60)
class ProjectSynchronizationTests(TestCase):
    def project(self):
        project = Project(
            name="Example",
            slug="example",
            repository_url="https://github.com/example/widget",
        )
        project.save()
        return project

    def test_fresh_project_is_not_refetched(self):
        project = self.project()
        project.last_synced_at = timezone.now()
        project.save(update_fields=["last_synced_at"])
        service = Mock()

        self.assertFalse(synchronize_project(project, service=service))
        service.get_repository.assert_not_called()

    def test_metadata_is_persisted(self):
        project = self.project()
        service = Mock()
        service.get_repository.return_value = {
            "name": "Widget",
            "repository_url": "https://github.com/example/widget",
            "description": "Test widget",
            "language": "Python",
            "star_count": 123,
        }

        self.assertTrue(synchronize_project(project, force=True, service=service))
        project.refresh_from_db()
        self.assertEqual(project.star_count, 123)
        self.assertEqual(project.description, "Test widget")
        self.assertIsNotNone(project.last_synced_at)

    def test_refresh_failure_preserves_existing_metadata(self):
        project = self.project()
        project.description = "Previous description"
        project.star_count = 99
        project.last_synced_at = timezone.now()
        project.save(
            update_fields=["description", "star_count", "last_synced_at"]
        )
        service = Mock()
        service.get_repository.side_effect = GitHubRepositoryNotFound()

        with self.assertRaises(GitHubRepositoryNotFound):
            synchronize_project(project, force=True, service=service)

        project.refresh_from_db()
        self.assertEqual(project.description, "Previous description")
        self.assertEqual(project.star_count, 99)
