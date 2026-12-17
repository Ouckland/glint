import uuid

from django.core.exceptions import ValidationError
from django.test import TestCase

from projects.models import Project
from widgets.models import WidgetConfig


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


class PublicWidgetConfigurationTests(TestCase):
    def setUp(self):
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
