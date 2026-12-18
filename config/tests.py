from django.test import SimpleTestCase
from django.urls import reverse
from django.contrib.auth.models import User
from django.test import TestCase

from projects.models import Project
from widgets.models import WidgetConfig


class HealthEndpointTests(SimpleTestCase):
    def test_health_returns_ok(self):
        response = self.client.get("/api/v1/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})


class MarketingPageTests(SimpleTestCase):
    def test_marketing_pages_render(self):
        for url in ("/", "/widget/", "/studio/", "/community/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    def test_home_contains_primary_navigation(self):
        response = self.client.get("/")

        self.assertContains(response, "Give your work")
        self.assertContains(response, "Widget")
        self.assertContains(response, "Studio")


class StudioAuthorizationTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password="test-password")
        self.other = User.objects.create_user("other", password="test-password")
        self.project = Project.objects.create(
            owner=self.owner,
            name="Private project",
            slug="private-project",
            repository_url="https://github.com/example/private-project",
        )
        self.widget = WidgetConfig.objects.create(project=self.project)

    def test_owner_can_open_owned_project_and_widget(self):
        self.client.force_login(self.owner)

        project_response = self.client.get(
            f"/studio/app/projects/{self.project.pk}/"
        )
        widget_response = self.client.get(
            f"/studio/app/widgets/{self.widget.pk}/"
        )

        self.assertEqual(project_response.status_code, 200)
        self.assertEqual(widget_response.status_code, 200)

    def test_other_user_cannot_open_project_or_widget(self):
        self.client.force_login(self.other)

        project_response = self.client.get(
            f"/studio/app/projects/{self.project.pk}/"
        )
        widget_response = self.client.get(
            f"/studio/app/widgets/{self.widget.pk}/"
        )

        self.assertEqual(project_response.status_code, 404)
        self.assertEqual(widget_response.status_code, 404)
