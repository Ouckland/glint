import json

from django.urls import reverse
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from datetime import timedelta
from config.static_headers import add_widget_cors_headers
from unittest.mock import patch

from projects.models import Project
from widgets.models import WidgetConfig, WidgetEvent
from projects.services.github import GitHubRepositoryNotFound


class HealthEndpointTests(SimpleTestCase):
    def test_health_returns_ok(self):
        response = self.client.get("/api/v1/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})


class WidgetApiCorsTests(SimpleTestCase):
    def test_api_allows_embeds_from_any_origin_without_credentials(self):
        response = self.client.get(
            "/api/v1/health/",
            HTTP_ORIGIN="https://customer.example",
        )

        self.assertEqual(response["Access-Control-Allow-Origin"], "*")
        self.assertNotIn("Access-Control-Allow-Credentials", response)

    def test_cors_does_not_apply_to_marketing_pages(self):
        response = self.client.get(
            "/",
            HTTP_ORIGIN="https://customer.example",
        )

        self.assertNotIn("Access-Control-Allow-Origin", response)


class StaticHeaderTests(SimpleTestCase):
    def test_widget_static_assets_allow_cross_origin_fetch(self):
        headers = {}

        add_widget_cors_headers(
            headers,
            "/tmp/widget.css",
            "/static/widgets/widget.css",
        )

        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")

    def test_other_static_assets_do_not_get_widget_cors_header(self):
        headers = {}

        add_widget_cors_headers(
            headers,
            "/tmp/site.css",
            "/static/glint/site.css",
        )

        self.assertNotIn("Access-Control-Allow-Origin", headers)


class MarketingPageTests(SimpleTestCase):
    def test_marketing_pages_render(self):
        for url in ("/", "/widget/", "/studio/", "/community/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    @override_settings(SITE_URL="https://useglint.onrender.com/")
    def test_home_includes_complete_server_rendered_social_metadata(self):
        response = self.client.get("/")
        home_description = (
            "Glint helps developers make useful projects easier to see, "
            "support and understand."
        )
        social_image_url = (
            "https://useglint.onrender.com/static/glint/social-preview.png"
        )

        self.assertContains(
            response,
            '<link rel="canonical" href="https://useglint.onrender.com/">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta property="og:type" content="website">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta property="og:title" content="Glint — Give your work its moment">',
            html=False,
        )
        self.assertContains(
            response,
            f'<meta property="og:description" content="{home_description}">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta property="og:url" content="https://useglint.onrender.com/">',
            html=False,
        )
        self.assertContains(
            response,
            f'<meta property="og:image" content="{social_image_url}">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta property="og:image:width" content="1200">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta property="og:image:height" content="630">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta property="og:site_name" content="Glint">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta name="twitter:card" content="summary_large_image">',
            html=False,
        )
        self.assertContains(
            response,
            '<meta name="twitter:title" content="Glint — Give your work its moment">',
            html=False,
        )
        self.assertContains(
            response,
            f'<meta name="twitter:description" content="{home_description}">',
            html=False,
        )
        self.assertContains(
            response,
            f'<meta name="twitter:image" content="{social_image_url}">',
            html=False,
        )

    @override_settings(SITE_URL="https://useglint.onrender.com")
    def test_marketing_metadata_is_page_specific(self):
        pages = (
            (
                "/widget/",
                "Glint Widget — Project support for any website",
                (
                    "A lightweight, framework-independent widget for bringing "
                    "repository support into the page visitors already use."
                ),
                "https://useglint.onrender.com/widget/",
            ),
            (
                "/studio/",
                "Glint Studio — Project and widget workspace",
                "A private workspace for managing projects, widgets and engagement analytics.",
                "https://useglint.onrender.com/studio/",
            ),
            (
                "/community/",
                "Glint Community — Coming later",
                "Glint Community is an upcoming developer community for showcasing projects and discovering interesting work.",
                "https://useglint.onrender.com/community/",
            ),
        )
        for url, title, description, canonical_url in pages:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(
                    response,
                    f'<meta property="og:title" content="{title}">',
                    html=False,
                )
                self.assertContains(
                    response,
                    f'<meta name="description" content="{description}">',
                    html=False,
                )
                self.assertContains(
                    response,
                    f'<link rel="canonical" href="{canonical_url}">',
                    html=False,
                )

    def test_home_contains_primary_navigation(self):
        response = self.client.get("/")

        self.assertContains(response, "Give your work")
        self.assertContains(response, "Widget")
        self.assertContains(response, "Studio")
        self.assertContains(response, "glint-mark.")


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


class StudioOverviewTests(TestCase):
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
        WidgetEvent.objects.create(
            widget=self.widget,
            event_type=WidgetEvent.EventType.IMPRESSION,
            origin_domain="example.com",
        )
        WidgetEvent.objects.create(
            widget=self.widget,
            event_type=WidgetEvent.EventType.CLICK,
            origin_domain="example.com",
        )
        ownerless = Project.objects.create(
            name="Legacy project",
            slug="legacy-project",
            repository_url="https://github.com/example/legacy-project",
        )
        WidgetConfig.objects.create(project=ownerless)
        other_project = Project.objects.create(
            owner=self.other,
            name="Other project",
            slug="other-project",
            repository_url="https://github.com/example/other-project",
        )
        WidgetConfig.objects.create(project=other_project)

    def test_overview_uses_owner_scoped_real_data(self):
        self.client.force_login(self.owner)

        response = self.client.get("/studio/app/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["project_count"], 1)
        self.assertEqual(response.context["widget_count"], 1)
        self.assertEqual(response.context["impression_count"], 1)
        self.assertEqual(response.context["click_count"], 1)
        self.assertEqual(list(response.context["recent_projects"]), [self.project])
        self.assertNotContains(response, 'property="og:title"', html=False)
        self.assertNotContains(response, 'name="twitter:card"', html=False)

    def test_ownerless_and_other_user_data_are_excluded(self):
        self.client.force_login(self.owner)

        response = self.client.get("/studio/app/")

        self.assertNotContains(response, "Legacy project")
        self.assertNotContains(response, "Other project")

    def test_empty_account_has_useful_empty_states(self):
        empty_user = User.objects.create_user(
            "empty-owner",
            password="test-password",
        )
        self.client.force_login(empty_user)

        response = self.client.get("/studio/app/")

        self.assertContains(response, "No projects yet")
        self.assertContains(response, "No widget activity yet")


class StudioProjectManagementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password="test-password")
        self.other = User.objects.create_user("other", password="test-password")
        self.project = Project.objects.create(
            owner=self.owner,
            name="Owned project",
            slug="owned-project",
            repository_url="https://github.com/example/owned-project",
            github_owner="example",
            github_repo="owned-project",
            star_count=8,
        )
        self.client.force_login(self.owner)

    def test_project_list_empty_state(self):
        Project.objects.filter(owner=self.owner).delete()

        response = self.client.get("/studio/app/projects/")

        self.assertContains(response, "No projects yet")

    def test_project_list_is_owner_scoped(self):
        other_project = Project.objects.create(
            owner=self.other,
            name="Other project",
            slug="other-project",
            repository_url="https://github.com/example/other-project",
        )

        response = self.client.get("/studio/app/projects/")

        self.assertContains(response, "Owned project")
        self.assertNotContains(response, "Other project")

    @patch("projects.views.GitHubRepositoryService")
    def test_project_creation_assigns_owner_and_metadata(self, service_cls):
        service_cls.return_value.get_repository.return_value = {
            "name": "Example Project",
            "repository_url": "https://github.com/example/example-project",
            "description": "Example description",
            "language": "Python",
            "star_count": 42,
        }

        response = self.client.post(
            "/studio/app/projects/add/",
            {"repository_url": "https://github.com/example/example-project"},
        )

        project = Project.objects.get(
            owner=self.owner,
            github_owner="example",
            github_repo="example-project",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(project.name, "Example Project")
        self.assertEqual(project.star_count, 42)

    @patch("projects.views.GitHubRepositoryService")
    def test_repeated_project_add_only_fetches_repository_once(self, service_cls):
        service_cls.return_value.get_repository.return_value = {
            "name": "Example Project",
            "repository_url": "https://github.com/example/example-project",
            "description": "Example description",
            "language": "Python",
            "star_count": 42,
        }
        data = {"repository_url": "https://github.com/example/example-project"}

        first_response = self.client.post("/studio/app/projects/add/", data)
        second_response = self.client.post("/studio/app/projects/add/", data)

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(second_response.status_code, 200)
        self.assertContains(second_response, "already added")
        service_cls.return_value.get_repository.assert_called_once_with(
            "example",
            "example-project",
        )

    def test_invalid_repository_url_is_rejected(self):
        response = self.client.post(
            "/studio/app/projects/add/",
            {"repository_url": "https://example.com/example/project"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "github.com")

    @patch("projects.views.GitHubRepositoryService")
    def test_nonexistent_repository_is_reported(self, service_cls):
        service_cls.return_value.get_repository.side_effect = (
            GitHubRepositoryNotFound("Repository not found")
        )

        response = self.client.post(
            "/studio/app/projects/add/",
            {"repository_url": "https://github.com/example/missing"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Repository not found")

    @patch("projects.views.GitHubRepositoryService")
    def test_duplicate_repository_is_rejected(self, service_cls):
        response = self.client.post(
            "/studio/app/projects/add/",
            {"repository_url": "https://github.com/example/owned-project"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already added")
        service_cls.assert_not_called()

    @patch("projects.views.GitHubRepositoryService")
    def test_different_owner_can_add_same_repository(self, service_cls):
        service_cls.return_value.get_repository.return_value = {
            "name": "Owned project",
            "repository_url": "https://github.com/example/owned-project",
            "description": "",
            "language": "",
            "star_count": 8,
        }
        self.client.force_login(self.other)

        response = self.client.post(
            "/studio/app/projects/add/",
            {"repository_url": "https://github.com/example/owned-project"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Project.objects.filter(
                owner=self.other,
                github_owner="example",
                github_repo="owned-project",
            ).exists()
        )

    def test_cross_user_project_access_returns_404(self):
        self.client.force_login(self.other)

        response = self.client.get(
            f"/studio/app/projects/{self.project.pk}/"
        )

        self.assertEqual(response.status_code, 404)

    @patch("projects.views.synchronize_project")
    def test_refresh_success(self, synchronize):
        response = self.client.post(
            f"/studio/app/projects/{self.project.pk}/refresh/"
        )

        self.assertEqual(response.status_code, 302)
        synchronize.assert_called_once_with(self.project, force=True)

    @patch("projects.views.synchronize_project")
    def test_refresh_failure_preserves_project(self, synchronize):
        synchronize.side_effect = GitHubRepositoryNotFound("Not found")

        response = self.client.post(
            f"/studio/app/projects/{self.project.pk}/refresh/"
        )

        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.star_count, 8)

    def test_owner_can_edit_project_name_and_slug(self):
        response = self.client.post(
            f"/studio/app/projects/{self.project.pk}/edit/",
            {
                "name": "Updated project",
                "slug": "updated-project",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Updated project")
        self.assertEqual(self.project.slug, "updated-project")

    def test_delete_cascades_widgets_and_events(self):
        widget = WidgetConfig.objects.create(project=self.project)
        WidgetEvent.objects.create(
            widget=widget,
            event_type=WidgetEvent.EventType.IMPRESSION,
            origin_domain="example.com",
        )

        response = self.client.post(
            f"/studio/app/projects/{self.project.pk}/delete/"
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())
        self.assertFalse(WidgetConfig.objects.filter(pk=widget.pk).exists())


class StudioAnalyticsTests(TestCase):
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
        WidgetEvent.objects.create(
            widget=self.widget,
            event_type=WidgetEvent.EventType.IMPRESSION,
            origin_domain="example.com",
        )
        WidgetEvent.objects.create(
            widget=self.widget,
            event_type=WidgetEvent.EventType.CLICK,
            origin_domain="example.com",
        )
        other_project = Project.objects.create(
            owner=self.other,
            name="Other project",
            slug="other-project",
            repository_url="https://github.com/example/other-project",
        )
        other_widget = WidgetConfig.objects.create(project=other_project)
        WidgetEvent.objects.create(
            widget=other_widget,
            event_type=WidgetEvent.EventType.CLICK,
            origin_domain="example.com",
        )
        self.client.force_login(self.owner)

    def test_analytics_uses_owner_scoped_events(self):
        response = self.client.get("/studio/app/widgets/analytics/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["impression_count"], 1)
        self.assertEqual(response.context["click_count"], 1)
        self.assertEqual(response.context["click_through_rate"], 100)
        html = response.content.decode()
        script_start = html.index(
            '<script id="traffic-chart-data" type="application/json">'
        ) + len('<script id="traffic-chart-data" type="application/json">')
        script_end = html.index("</script>", script_start)
        chart_data = json.loads(html[script_start:script_end])
        self.assertIsInstance(chart_data, list)
        self.assertTrue(
            any(
                row["impressions"] == 1 and row["clicks"] == 1
                for row in chart_data
            )
        )

    def test_widget_analytics_is_owner_scoped(self):
        response = self.client.get(
            f"/studio/app/widgets/{self.widget.pk}/analytics/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_widget"], self.widget)

    def test_cross_user_widget_analytics_returns_404(self):
        other_widget = WidgetConfig.objects.filter(
            project__owner=self.other
        ).first()
        self.client.force_login(self.other)

        response = self.client.get(
            f"/studio/app/widgets/{self.widget.pk}/analytics/"
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_date_filter_is_safe(self):
        response = self.client.get(
            "/studio/app/widgets/analytics/?from=invalid"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["impression_count"], 1)

    def test_date_filter_applies_to_widget_summaries(self):
        old_event = WidgetEvent.objects.filter(
            widget=self.widget,
            event_type=WidgetEvent.EventType.IMPRESSION,
        ).first()
        WidgetEvent.objects.filter(pk=old_event.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )

        response = self.client.get(
            "/studio/app/widgets/analytics/?from="
            + timezone.localdate().isoformat()
        )

        summary = response.context["widget_summaries"].get(pk=self.widget.pk)
        self.assertEqual(summary.impressions, 0)
