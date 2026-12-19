import uuid
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.test import TestCase

from projects.models import Project
from projects.services.github import GitHubRepositoryError
from widgets.models import WidgetConfig, WidgetEvent


class WidgetConfigModelTests(TestCase):
    def setUp(self):
        self.project = Project.objects.create(
            name="Example Project",
            slug="example-project",
            repository_url="https://github.com/example/widget",
            star_count=42,
        )

    def test_defaults_and_public_id(self):
        widget = WidgetConfig.objects.create(project=self.project)

        self.assertEqual(widget.position, "inline")
        self.assertEqual(widget.theme, "light")
        self.assertEqual(widget.message, "Enjoying this project?")
        self.assertEqual(widget.button_label, "Star on GitHub")
        self.assertTrue(widget.show_star_count)
        self.assertTrue(widget.is_active)
        self.assertIsInstance(widget.public_id, uuid.UUID)

    def test_blank_message_is_rejected(self):
        with self.assertRaises(ValidationError):
            WidgetConfig.objects.create(project=self.project, message="   ")

    def test_invalid_choices_are_rejected(self):
        with self.assertRaises(ValidationError):
            WidgetConfig.objects.create(
                project=self.project,
                position="sidebar",
                theme="blue",
            )

    def test_widget_requires_a_github_linked_project(self):
        user = User.objects.create_user("standalone-owner", password="test-password")
        project = Project.objects.create(
            owner=user,
            name="Standalone project",
            slug="standalone-project",
        )

        with self.assertRaises(ValidationError):
            WidgetConfig.objects.create(project=project)


class PublicWidgetConfigurationTests(TestCase):
    def setUp(self):
        synchronizer = patch("widgets.views.synchronize_project")
        self.mock_synchronize_project = synchronizer.start()
        self.addCleanup(synchronizer.stop)
        self.project = Project.objects.create(
            name="Example Project",
            slug="example-project",
            repository_url="https://github.com/example/widget",
            star_count=42,
        )

    def url(self, widget):
        return f"/api/v1/widgets/{widget.public_id}/"

    def test_successful_retrieval(self):
        widget = WidgetConfig.objects.create(
            project=self.project,
            position="floating",
            theme="dark",
            message="Support this project",
            button_label="View on GitHub",
            show_star_count=False,
        )

        response = self.client.get(self.url(widget))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "project": {
                    "name": "Example Project",
                    "repository_url": "https://github.com/example/widget",
                    "star_count": 42,
                },
                "widget": {
                    "position": "floating",
                    "theme": "dark",
                    "message": "Support this project",
                    "button_label": "View on GitHub",
                    "show_star_count": False,
                },
            },
        )

    def test_unknown_identifier_returns_404(self):
        response = self.client.get(f"/api/v1/widgets/{uuid.uuid4()}/")

        self.assertEqual(response.status_code, 404)

    def test_inactive_widget_returns_404(self):
        widget = WidgetConfig.objects.create(project=self.project, is_active=False)

        response = self.client.get(self.url(widget))

        self.assertEqual(response.status_code, 404)

    def test_deleted_project_returns_404(self):
        widget = WidgetConfig.objects.create(project=self.project)
        self.project.delete()

        response = self.client.get(self.url(widget))

        self.assertEqual(response.status_code, 404)

    def test_invalid_identifier_returns_404(self):
        response = self.client.get("/api/v1/widgets/not-a-uuid/")

        self.assertEqual(response.status_code, 404)

    def test_configuration_read_requests_stale_metadata_refresh(self):
        widget = WidgetConfig.objects.create(project=self.project)

        response = self.client.get(self.url(widget))

        self.assertEqual(response.status_code, 200)
        self.mock_synchronize_project.assert_called_once_with(self.project)

    def test_configuration_read_can_force_metadata_refresh(self):
        widget = WidgetConfig.objects.create(project=self.project)

        response = self.client.get(self.url(widget) + "?refresh=1")

        self.assertEqual(response.status_code, 200)
        self.mock_synchronize_project.assert_called_once_with(
            self.project,
            force=True,
        )

    def test_configuration_read_survives_refresh_failure(self):
        widget = WidgetConfig.objects.create(project=self.project)
        self.mock_synchronize_project.side_effect = GitHubRepositoryError(
            "GitHub unavailable"
        )

        response = self.client.get(self.url(widget))

        self.assertEqual(response.status_code, 200)


class WidgetEventTests(TestCase):
    def setUp(self):
        cache.clear()
        self.project = Project.objects.create(
            name="Example Project",
            slug="example-project",
            repository_url="https://github.com/example/widget",
        )
        self.widget = WidgetConfig.objects.create(project=self.project)

    def post_event(self, payload):
        return self.client.post(
            f"/api/v1/widgets/{self.widget.public_id}/events/",
            payload,
            content_type="application/json",
        )

    def test_impression_and_click_are_recorded(self):
        for event_type in ("impression", "click"):
            with self.subTest(event_type=event_type):
                response = self.post_event(
                    {
                        "event_type": event_type,
                        "origin": "https://Example.COM/some/path",
                    }
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"accepted": True})

        self.assertEqual(
            list(
                WidgetEvent.objects.values_list("event_type", "origin_domain")
            ),
            [("impression", "example.com"), ("click", "example.com")],
        )

    def test_invalid_event_type_is_rejected(self):
        response = self.post_event(
            {"event_type": "star", "origin": "https://example.com"}
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_origin_is_rejected(self):
        response = self.post_event(
            {"event_type": "impression", "origin": "not-a-url"}
        )

        self.assertEqual(response.status_code, 400)

    def test_unknown_widget_returns_404(self):
        response = self.client.post(
            f"/api/v1/widgets/{uuid.uuid4()}/events/",
            {"event_type": "impression", "origin": "https://example.com"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)

    def test_inactive_widget_returns_404(self):
        self.widget.is_active = False
        self.widget.save()

        response = self.post_event(
            {"event_type": "impression", "origin": "https://example.com"}
        )

        self.assertEqual(response.status_code, 404)

    def test_oversized_request_is_rejected(self):
        response = self.client.post(
            f"/api/v1/widgets/{self.widget.public_id}/events/",
            '{"event_type":"impression","origin":"https://example.com","extra":"' + ("x" * 3000) + '"}',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)

    def test_malformed_json_is_rejected(self):
        response = self.client.post(
            f"/api/v1/widgets/{self.widget.public_id}/events/",
            '{"event_type"',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)

    def test_anonymous_user_cannot_read_analytics_endpoint(self):
        response = self.client.get("/api/v1/widgets/events/")

        self.assertIn(response.status_code, (404, 405))


class StudioWidgetManagementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password="test-password")
        self.other = User.objects.create_user("other", password="test-password")
        self.project = Project.objects.create(
            owner=self.owner,
            name="Owned project",
            slug="owned-project",
            repository_url="https://github.com/example/owned-project",
        )
        self.widget = WidgetConfig.objects.create(project=self.project)
        self.client.force_login(self.owner)

    def test_widget_list_is_owner_scoped(self):
        other_project = Project.objects.create(
            owner=self.other,
            name="Other project",
            slug="other-project",
            repository_url="https://github.com/example/other-project",
        )
        WidgetConfig.objects.create(project=other_project)

        response = self.client.get("/studio/app/widgets/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Owned project")
        self.assertNotContains(response, "Other project")

    def test_create_widget_assigns_owned_project(self):
        response = self.client.post(
            "/studio/app/widgets/add/",
            {
                "project": str(self.project.pk),
                "position": "floating",
                "theme": "dark",
                "message": "Support this project",
                "button_label": "View on GitHub",
                "show_star_count": "on",
                "is_active": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        widget = WidgetConfig.objects.get(
            project=self.project,
            position="floating",
            theme="dark",
        )
        self.assertEqual(widget.message, "Support this project")

    def test_cross_user_project_cannot_be_selected(self):
        other_project = Project.objects.create(
            owner=self.other,
            name="Other project",
            slug="other-project",
            repository_url="https://github.com/example/other-project",
        )

        response = self.client.post(
            "/studio/app/widgets/add/",
            {
                "project": str(other_project.pk),
                "position": "inline",
                "theme": "light",
                "message": "Support",
                "button_label": "Star",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            WidgetConfig.objects.filter(project=other_project).exists()
        )

    def test_edit_widget_configuration(self):
        response = self.client.post(
            f"/studio/app/widgets/{self.widget.pk}/",
            {
                "position": "floating",
                "theme": "dark",
                "message": "Updated message",
                "button_label": "Updated label",
                "show_star_count": "on",
                "is_active": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.widget.refresh_from_db()
        self.assertEqual(self.widget.position, "floating")
        self.assertEqual(self.widget.theme, "dark")
        self.assertEqual(self.widget.message, "Updated message")

    def test_cross_user_widget_returns_404(self):
        self.client.force_login(self.other)

        response = self.client.get(
            f"/studio/app/widgets/{self.widget.pk}/"
        )

        self.assertEqual(response.status_code, 404)

    def test_preview_and_embed_render(self):
        preview = self.client.get(
            f"/studio/app/widgets/{self.widget.pk}/preview/"
        )
        embed = self.client.get(
            f"/studio/app/widgets/{self.widget.pk}/embed/"
        )

        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, "data-glint-preview")
        self.assertEqual(embed.status_code, 200)
        self.assertContains(embed, "data-glint-widget")
        self.assertContains(embed, "data-glint-position")

    def test_delete_widget_and_events(self):
        WidgetEvent.objects.create(
            widget=self.widget,
            event_type=WidgetEvent.EventType.IMPRESSION,
            origin_domain="example.com",
        )

        response = self.client.post(
            f"/studio/app/widgets/{self.widget.pk}/delete/"
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(WidgetConfig.objects.filter(pk=self.widget.pk).exists())
