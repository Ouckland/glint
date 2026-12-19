from datetime import timedelta
from io import BytesIO, StringIO

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from community.forms import DeveloperProfileForm
from community.models import (
    Category,
    CommunityNotification,
    DeveloperProfile,
    ProjectBookmark,
    ProjectLike,
    ProjectPublication,
    ProjectReport,
    Technology,
)
from community.validators import validate_community_image
from projects.models import Project


class DeveloperProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="builder",
            password="test-password",
        )
        self.profile = self.user.community_profile

    def test_new_user_gets_private_profile(self):
        self.assertFalse(self.profile.is_public)
        self.assertIsNone(self.profile.handle)

    def test_public_profile_requires_handle(self):
        form = DeveloperProfileForm(
            data={
                "handle": "",
                "display_name": "Builder",
                "bio": "",
                "website_url": "",
                "github_url": "",
                "location": "",
                "technology_names": "",
                "is_public": "on",
            },
            instance=self.profile,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("handle", form.errors)

    def test_owner_can_open_profile_editor(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("community:profile_edit"))

        self.assertEqual(response.status_code, 200)

    def test_private_profiles_are_not_publicly_discoverable(self):
        response = self.client.get(reverse("community:developers"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.client.get(
                reverse("community:developer_detail", args=["private-builder"])
            ).status_code,
            404,
        )

    def test_community_home_is_the_discovery_page(self):
        response = self.client.get(reverse("community:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Discover what's being built.")


class CommunityImageValidationTests(TestCase):
    def test_accepts_valid_png_upload(self):
        image_buffer = BytesIO()
        Image.new("RGB", (2, 2), color="blue").save(image_buffer, format="PNG")
        upload = SimpleUploadedFile(
            "avatar.png",
            image_buffer.getvalue(),
            content_type="image/png",
        )

        self.assertIsNone(validate_community_image(upload))

    def test_rejects_invalid_image_contents(self):
        upload = SimpleUploadedFile(
            "avatar.jpg",
            b"not an image",
            content_type="image/jpeg",
        )

        with self.assertRaises(ValidationError):
            validate_community_image(upload)


class ProjectPublicationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="maker",
            password="test-password",
        )
        self.profile = self.user.community_profile
        self.project = Project.objects.create(
            owner=self.user,
            name="Community Demo",
            slug="community-demo",
        )
        self.client.force_login(self.user)
        self.manage_url = reverse(
            "community_studio:manage_project",
            args=[self.project.pk],
        )
        self.publication_data = {
            "title": "Community Demo",
            "slug": "community-demo-public",
            "short_description": "A demo published to the community.",
            "description": "A longer project description.",
            "website_url": "https://example.com/demo",
            "project_status": ProjectPublication.ProjectStatus.LAUNCHED,
            "technology_names": "Django, Python",
        }

    def test_publishing_requires_an_explicitly_public_profile(self):
        response = self.client.post(
            self.manage_url,
            {**self.publication_data, "action": "publish"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Make your developer profile public")
        self.assertFalse(ProjectPublication.objects.filter(project=self.project).exists())

    def test_publish_preview_and_unpublish_flow(self):
        self.profile.handle = "maker"
        self.profile.is_public = True
        self.profile.save()

        response = self.client.post(
            self.manage_url,
            {**self.publication_data, "action": "publish"},
        )

        publication = ProjectPublication.objects.get(project=self.project)
        self.assertRedirects(
            response,
            reverse("community:project_detail", args=[publication.slug]),
        )
        self.assertEqual(publication.publication_status, "published")
        self.assertEqual(
            list(publication.technologies.values_list("name", flat=True)),
            ["Django", "Python"],
        )

        public_response = self.client.get(
            reverse("community:project_detail", args=[publication.slug])
        )
        self.assertEqual(public_response.status_code, 200)
        self.assertContains(public_response, publication.title)

        response = self.client.post(
            reverse(
                "community_studio:unpublish_project",
                args=[self.project.pk],
            )
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.get(
                reverse("community:project_detail", args=[publication.slug])
            ).status_code,
            404,
        )

    def test_only_the_project_owner_can_view_a_private_preview(self):
        publication = ProjectPublication.objects.create(
            project=self.project,
            title="Draft",
            slug="private-draft",
            short_description="A private draft.",
        )
        other_user = User.objects.create_user(
            username="visitor",
            password="test-password",
        )
        self.client.force_login(other_user)

        response = self.client.get(
            reverse(
                "community_studio:project_preview",
                args=[self.project.pk],
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(publication.publication_status, "draft")

    def test_published_projects_prevent_profile_from_becoming_private(self):
        self.profile.handle = "maker"
        self.profile.is_public = True
        self.profile.save()
        ProjectPublication.objects.create(
            project=self.project,
            title="Published",
            slug="published-project",
            short_description="A published project.",
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        )
        form = DeveloperProfileForm(
            data={
                "handle": "maker",
                "display_name": "",
                "bio": "",
                "website_url": "",
                "github_url": "",
                "location": "",
                "technology_names": "",
            },
            instance=self.profile,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("is_public", form.errors)

    def test_ownerless_projects_cannot_be_published(self):
        legacy_project = Project.objects.create(
            name="Legacy",
            slug="legacy-community-project",
        )
        publication = ProjectPublication(
            project=legacy_project,
            title="Legacy",
            slug="legacy-published-project",
            short_description="An ownerless project.",
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        )

        with self.assertRaises(ValidationError):
            publication.save()


class PublicProfileDiscoveryTests(TestCase):
    def test_public_directory_excludes_ownerless_or_private_content(self):
        user = User.objects.create_user("public-maker", password="test-password")
        profile = DeveloperProfile.objects.get(user=user)
        profile.handle = "public-maker"
        profile.is_public = True
        profile.save()
        project = Project.objects.create(
            owner=user,
            name="Published Project",
            slug="published-profile-project",
        )
        ProjectPublication.objects.create(
            project=project,
            title="Published Project",
            slug="published-profile-project-page",
            short_description="Public project.",
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        )

        response = self.client.get(reverse("community:developers"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "public-maker")
        self.assertContains(response, "1 published project")
        self.assertContains(response, "Published Project")

        private_user = User.objects.create_user(
            "private-maker",
            password="test-password",
        )
        private_project = Project.objects.create(
            owner=private_user,
            name="Private",
            slug="private-profile-project",
        )
        ProjectPublication.objects.create(
            project=private_project,
            title="Private project",
            slug="private-project-page",
            short_description="Not public.",
        )
        self.assertEqual(
            self.client.get(
                reverse(
                    "community:project_detail",
                    args=["private-project-page"],
                )
            ).status_code,
            404,
        )


class CommunityDiscoveryTests(TestCase):
    def setUp(self):
        self.owner = self.make_public_user("discovery-maker")
        self.other_owner = self.make_public_user("second-builder")
        self.finance = Category.objects.create(name="Finance", slug="finance")
        self.productivity = Category.objects.create(
            name="Productivity",
            slug="productivity",
        )
        self.python = Technology.objects.create(name="Python", slug="python")
        self.django = Technology.objects.create(name="Django", slug="django")
        self.rust = Technology.objects.create(name="Rust", slug="rust")
        self.naira = self.make_publication(
            owner=self.owner,
            slug="naira-wrapped",
            title="Naira Wrapped",
            short_description="Understand your money.",
            description="A finance dashboard for tracking Naira spending.",
            category=self.finance,
            technologies=[self.python],
            status=ProjectPublication.ProjectStatus.LAUNCHED,
            days_ago=3,
        )
        self.habit = self.make_publication(
            owner=self.other_owner,
            slug="habit-garden",
            title="Habit Garden",
            short_description="Grow better habits.",
            description="A calm planner for daily routines.",
            category=self.productivity,
            technologies=[self.python, self.django],
            status=ProjectPublication.ProjectStatus.BUILDING,
            days_ago=2,
        )
        self.rust_project = self.make_publication(
            owner=self.owner,
            slug="rust-tools",
            title="Rust Tools",
            short_description="Small tools for Rust developers.",
            description="Utilities for building reliable software.",
            category=self.finance,
            technologies=[self.rust],
            status=ProjectPublication.ProjectStatus.ARCHIVED,
            days_ago=1,
        )
        self.draft = self.make_publication(
            owner=self.owner,
            slug="private-finance-draft",
            title="Private Finance Draft",
            short_description="A not-yet-published finance project.",
            category=self.finance,
            technologies=[self.python],
            publication_status=ProjectPublication.PublicationStatus.DRAFT,
        )
        self.unpublished = self.make_publication(
            owner=self.owner,
            slug="unpublished-finance",
            title="Unpublished Finance",
            short_description="A previously shared finance project.",
            category=self.finance,
            technologies=[self.python],
            publication_status=ProjectPublication.PublicationStatus.UNPUBLISHED,
        )

    def make_public_user(self, username):
        user = User.objects.create_user(username=username, password="test-password")
        profile = user.community_profile
        profile.handle = username
        profile.is_public = True
        profile.save()
        return user

    def make_publication(
        self,
        owner,
        slug,
        title,
        short_description,
        description="",
        category=None,
        technologies=(),
        status=ProjectPublication.ProjectStatus.BUILDING,
        days_ago=0,
        publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
    ):
        project = Project.objects.create(
            owner=owner,
            name=title,
            slug=f"studio-{slug}",
        )
        publication = ProjectPublication.objects.create(
            project=project,
            title=title,
            slug=slug,
            short_description=short_description,
            description=description,
            category=category,
            project_status=status,
            publication_status=publication_status,
            published_at=(
                timezone.now() - timedelta(days=days_ago)
                if publication_status == ProjectPublication.PublicationStatus.PUBLISHED
                else None
            ),
        )
        publication.technologies.set(technologies)
        return publication

    def test_homepage_lists_real_published_projects_and_taxonomies(self):
        response = self.client.get(reverse("community:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.naira.title)
        self.assertContains(response, self.habit.title)
        self.assertNotContains(response, self.draft.title)
        self.assertNotContains(response, self.unpublished.title)
        self.assertContains(response, "Finance")
        self.assertContains(response, "Python")
        self.assertNotContains(response, "Featured projects")
        self.assertNotContains(response, "Popular projects")

    def test_anonymous_project_directory_shows_only_public_publications(self):
        response = self.client.get(reverse("community:projects"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.naira.title)
        self.assertContains(response, self.habit.title)
        self.assertContains(response, self.rust_project.title)
        self.assertNotContains(response, self.draft.title)
        self.assertNotContains(response, self.unpublished.title)

    def test_search_is_case_insensitive_across_project_and_taxonomy_fields(self):
        for term in ("NAIRA", "tracking Naira", "Python", "Finance", "discovery-maker"):
            with self.subTest(term=term):
                response = self.client.get(
                    reverse("community:projects"),
                    {"q": term},
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, self.naira.title)
                self.assertNotContains(response, self.draft.title)

    def test_search_and_category_technology_and_status_filters_combine(self):
        response = self.client.get(
            reverse("community:projects"),
            {
                "q": "finance",
                "category": "finance",
                "technology": "python",
                "status": ProjectPublication.ProjectStatus.LAUNCHED,
            },
        )

        self.assertContains(response, self.naira.title)
        self.assertNotContains(response, self.habit.title)
        self.assertNotContains(response, self.rust_project.title)

    def test_category_technology_and_status_filters(self):
        url = reverse("community:projects")
        with self.subTest(filter="category"):
            response = self.client.get(url, {"category": "productivity"})
            self.assertContains(response, self.habit.title)
            self.assertNotContains(response, self.naira.title)
        with self.subTest(filter="technology"):
            response = self.client.get(url, {"technology": "django"})
            self.assertContains(response, self.habit.title)
            self.assertNotContains(response, self.naira.title)
        with self.subTest(filter="status"):
            response = self.client.get(
                url,
                {"status": ProjectPublication.ProjectStatus.ARCHIVED},
            )
            self.assertContains(response, self.rust_project.title)
            self.assertNotContains(response, self.naira.title)

    def test_invalid_filter_values_are_rejected_and_reported(self):
        response = self.client.get(
            reverse("community:projects"),
            {"category": "hidden-private-category", "q": "x" * 101},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Check your search and filters")
        self.assertNotContains(response, self.draft.title)

    def test_no_results_state_and_clear_link_are_rendered(self):
        response = self.client.get(
            reverse("community:projects"),
            {"q": "nothing-matches-this-query"},
        )

        self.assertContains(response, "No projects match those filters")
        self.assertContains(response, reverse("community:projects"))

    def test_sorting_recent_updated_and_supported(self):
        url = reverse("community:projects")
        recent = self.client.get(url).content.decode()
        self.assertLess(recent.index(self.rust_project.title), recent.index(self.habit.title))

        ProjectPublication.objects.filter(pk=self.naira.pk).update(
            updated_at=timezone.now() + timedelta(days=1)
        )
        updated = self.client.get(url, {"sort": "updated"}).content.decode()
        self.assertLess(updated.index(self.naira.title), updated.index(self.rust_project.title))

        supporter = User.objects.create_user("supporter", password="test-password")
        ProjectLike.objects.create(user=supporter, publication=self.habit)
        popular = self.client.get(url, {"sort": "popular"}).content.decode()
        self.assertLess(popular.index(self.habit.title), popular.index(self.naira.title))

    def test_pagination_preserves_active_filters(self):
        for index in range(13):
            self.make_publication(
                owner=self.owner,
                slug=f"extra-project-{index}",
                title=f"Extra Project {index}",
                short_description="A paginated project.",
                category=self.finance,
                technologies=[self.python],
            )

        response = self.client.get(
            reverse("community:projects"),
            {"category": "finance", "technology": "python", "page": 1},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Page 1 of 2")
        self.assertContains(
            response,
            "?category=finance&amp;technology=python&amp;page=2",
        )

    def test_project_detail_shows_public_data_and_related_projects(self):
        response = self.client.get(
            reverse("community:project_detail", args=[self.naira.slug])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.naira.description)
        self.assertContains(response, "Published")
        self.assertContains(response, self.rust_project.title)
        self.assertNotContains(response, self.draft.title)

    def test_public_profile_only_lists_its_published_projects(self):
        response = self.client.get(
            reverse(
                "community:developer_detail",
                args=[self.owner.community_profile.handle],
            )
        )

        self.assertContains(response, self.naira.title)
        self.assertContains(response, self.rust_project.title)
        self.assertNotContains(response, self.draft.title)
        self.assertNotContains(response, self.unpublished.title)

    def test_authenticated_directory_reflects_current_engagement(self):
        supporter = User.objects.create_user("signed-in-reader", password="test-password")
        ProjectLike.objects.create(user=supporter, publication=self.naira)
        ProjectBookmark.objects.create(user=supporter, publication=self.naira)
        self.client.force_login(supporter)

        response = self.client.get(reverse("community:projects"))

        self.assertContains(response, "aria-pressed=\"true\"")
        self.assertContains(response, "1 support")


class CommunityEngagementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("project-owner", password="test-password")
        self.owner.community_profile.handle = "project-owner"
        self.owner.community_profile.is_public = True
        self.owner.community_profile.save()
        self.project = Project.objects.create(
            owner=self.owner,
            name="Supportable Project",
            slug="supportable-project",
        )
        self.publication = ProjectPublication.objects.create(
            project=self.project,
            title="Supportable Project",
            slug="supportable-project-page",
            short_description="A project for interaction tests.",
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
            published_at=timezone.now(),
        )
        self.user = User.objects.create_user("community-member", password="test-password")
        self.like_url = reverse(
            "community:project_like",
            args=[self.publication.slug],
        )
        self.bookmark_url = reverse(
            "community:project_bookmark",
            args=[self.publication.slug],
        )

    def post_json(self, url, action):
        return self.client.post(
            url,
            {"action": action},
            HTTP_ACCEPT="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

    def test_like_and_unlike_are_idempotent_and_counts_remain_correct(self):
        self.client.force_login(self.user)

        first = self.post_json(self.like_url, "like")
        repeated = self.post_json(self.like_url, "like")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), {
            "active": True,
            "count": 1,
            "message": "Support added.",
        })
        self.assertEqual(repeated.json()["count"], 1)
        self.assertEqual(ProjectLike.objects.count(), 1)

        removed = self.post_json(self.like_url, "unlike")
        repeated_remove = self.post_json(self.like_url, "unlike")

        self.assertEqual(removed.json()["active"], False)
        self.assertEqual(repeated_remove.json()["count"], 0)
        self.assertFalse(ProjectLike.objects.exists())

    def test_anonymous_like_is_rejected_with_login_prompt(self):
        response = self.post_json(self.like_url, "like")

        self.assertEqual(response.status_code, 401)
        self.assertIn("login_url", response.json())
        self.assertFalse(ProjectLike.objects.exists())

    def test_users_cannot_support_their_own_project(self):
        self.client.force_login(self.owner)

        response = self.post_json(self.like_url, "like")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"], "You cannot support your own project.")
        self.assertFalse(ProjectLike.objects.exists())

    def test_unpublished_projects_cannot_be_liked_or_bookmarked(self):
        draft_project = Project.objects.create(
            owner=self.owner,
            name="Draft",
            slug="interaction-draft",
        )
        draft = ProjectPublication.objects.create(
            project=draft_project,
            title="Draft",
            slug="interaction-draft-page",
            short_description="Private draft.",
        )
        self.client.force_login(self.user)

        like_response = self.post_json(
            reverse("community:project_like", args=[draft.slug]),
            "like",
        )
        bookmark_response = self.post_json(
            reverse("community:project_bookmark", args=[draft.slug]),
            "bookmark",
        )

        self.assertEqual(like_response.status_code, 404)
        self.assertEqual(bookmark_response.status_code, 404)
        with self.assertRaises(ValidationError):
            ProjectLike.objects.create(user=self.user, publication=draft)
        with self.assertRaises(ValidationError):
            ProjectBookmark.objects.create(user=self.user, publication=draft)

    def test_bookmark_and_remove_are_idempotent(self):
        self.client.force_login(self.user)

        first = self.post_json(self.bookmark_url, "bookmark")
        repeated = self.post_json(self.bookmark_url, "bookmark")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["active"], True)
        self.assertEqual(ProjectBookmark.objects.count(), 1)
        self.assertEqual(repeated.json()["active"], True)
        self.assertEqual(ProjectBookmark.objects.count(), 1)

        removed = self.post_json(self.bookmark_url, "unbookmark")
        repeated_remove = self.post_json(self.bookmark_url, "unbookmark")

        self.assertEqual(removed.json()["active"], False)
        self.assertEqual(repeated_remove.json()["active"], False)
        self.assertFalse(ProjectBookmark.objects.exists())

    def test_bookmark_records_are_unique_at_database_level(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectBookmark.objects.bulk_create(
                    [
                        ProjectBookmark(user=self.user, publication=self.publication),
                        ProjectBookmark(user=self.user, publication=self.publication),
                    ]
                )

    def test_like_records_are_unique_at_database_level(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectLike.objects.bulk_create(
                    [
                        ProjectLike(user=self.user, publication=self.publication),
                        ProjectLike(user=self.user, publication=self.publication),
                    ]
                )

    def test_saved_projects_are_private_and_login_protected(self):
        self.client.force_login(self.user)
        self.post_json(self.bookmark_url, "bookmark")

        response = self.client.get(reverse("community:bookmarks"))

        self.assertContains(response, self.publication.title)
        self.assertContains(response, "visible only to you")

        other_user = User.objects.create_user("other-member", password="test-password")
        self.client.force_login(other_user)
        other_response = self.client.get(reverse("community:bookmarks"))
        self.assertContains(other_response, "No saved projects yet")
        self.assertNotContains(other_response, self.publication.title)

    def test_anonymous_saved_projects_redirect_through_login(self):
        response = self.client.get(reverse("community:bookmarks"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('community:bookmarks')}",
        )

    def test_csrf_is_required_for_state_changes(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        detail = client.get(
            reverse("community:project_detail", args=[self.publication.slug])
        )
        csrf_token = detail.cookies["csrftoken"].value

        rejected = client.post(
            self.like_url,
            {"action": "like"},
            HTTP_ACCEPT="application/json",
        )
        accepted = client.post(
            self.like_url,
            {"action": "like", "csrfmiddlewaretoken": csrf_token},
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(rejected.status_code, 403)
        self.assertEqual(accepted.status_code, 200)


class CommunityNotificationsAndReportingTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("notice-owner", password="test-password")
        self.owner.community_profile.handle = "notice-owner"
        self.owner.community_profile.is_public = True
        self.owner.community_profile.save()
        self.project = Project.objects.create(
            owner=self.owner,
            name="Notifier",
            slug="notifier-project",
        )
        self.publication = ProjectPublication.objects.create(
            project=self.project,
            title="Notifier",
            slug="notifier-public",
            short_description="A project with real notifications.",
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
            published_at=timezone.now(),
        )
        self.member = User.objects.create_user("notice-member", password="test-password")

    def test_support_creates_one_notification_and_unlike_removes_it(self):
        like_url = reverse("community:project_like", args=[self.publication.slug])
        self.client.force_login(self.member)

        self.post_json(like_url, "like")
        self.post_json(like_url, "like")

        notification = CommunityNotification.objects.get(
            recipient=self.owner,
            actor=self.member,
            publication=self.publication,
        )
        self.assertIsNone(notification.read_at)
        self.client.force_login(self.owner)
        self.assertContains(
            self.client.get(reverse("community:notifications")),
            "supported",
        )

        self.client.force_login(self.member)
        self.post_json(like_url, "unlike")
        self.assertFalse(CommunityNotification.objects.exists())

    def post_json(self, url, action):
        return self.client.post(
            url,
            {"action": action},
            HTTP_ACCEPT="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

    def test_mark_all_notifications_read(self):
        notification = CommunityNotification.objects.create(
            recipient=self.owner,
            actor=self.member,
            publication=self.publication,
        )
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("community:notifications_mark_read")
        )

        self.assertRedirects(response, reverse("community:notifications"))
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_project_report_requires_login_and_duplicate_pending_report_is_prevented(self):
        report_url = reverse(
            "community:project_report",
            args=[self.publication.slug],
        )

        anonymous = self.client.post(
            report_url,
            {"reason": "spam", "details": "Misleading project."},
        )
        self.assertEqual(anonymous.status_code, 302)
        self.assertIn(reverse("accounts:login"), anonymous.url)

        self.client.force_login(self.member)
        first = self.client.post(
            report_url,
            {"reason": "spam", "details": "Misleading project."},
        )
        second = self.client.post(
            report_url,
            {"reason": "spam", "details": "Duplicate report."},
        )

        self.assertRedirects(
            first,
            reverse("community:project_detail", args=[self.publication.slug]),
        )
        self.assertEqual(ProjectReport.objects.count(), 1)
        self.assertEqual(second.status_code, 302)

    def test_trending_rail_uses_supports_from_the_last_week(self):
        recent_supporter = User.objects.create_user(
            "recent-supporter",
            password="test-password",
        )
        old_supporter = User.objects.create_user(
            "old-supporter",
            password="test-password",
        )
        recent_like = ProjectLike.objects.create(
            user=recent_supporter,
            publication=self.publication,
        )
        ProjectLike.objects.filter(pk=recent_like.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        old_like = ProjectLike.objects.create(
            user=old_supporter,
            publication=self.publication,
        )
        ProjectLike.objects.filter(pk=old_like.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )

        response = self.client.get(reverse("community:home"))

        self.assertContains(response, "Trending this week")
        self.assertContains(response, "1 new support")


class SeedCommunityCommandTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_command_is_idempotent_and_creates_demo_community_data(self):
        output = StringIO()

        call_command("seed_community", stdout=output)
        call_command("seed_community", stdout=StringIO())

        self.assertEqual(ProjectPublication.objects.count(), 7)
        self.assertEqual(ProjectLike.objects.count(), 7)
        self.assertEqual(ProjectBookmark.objects.count(), 3)
        self.assertEqual(CommunityNotification.objects.count(), 7)
        self.assertEqual(ProjectReport.objects.count(), 1)
        self.assertTrue(
            User.objects.get(username="glint-demo-ava").check_password(
                "glint-community-demo-2026"
            )
        )
        self.assertContains(
            self.client.get(
                reverse("community:developer_detail", args=["demo-ava"])
            ),
            "Tiny Atlas",
        )
        self.assertIn("Community demo data is ready.", output.getvalue())

    @override_settings(DEBUG=False)
    def test_seed_command_refuses_to_run_when_debug_is_disabled(self):
        with self.assertRaises(CommandError):
            call_command("seed_community", stdout=StringIO())

        self.assertFalse(
            User.objects.filter(username__startswith="glint-demo-").exists()
        )
