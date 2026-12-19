from io import BytesIO

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from community.forms import DeveloperProfileForm
from community.models import DeveloperProfile, ProjectPublication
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

    def test_community_marketing_page_remains_available(self):
        response = self.client.get("/community/")

        self.assertEqual(response.status_code, 200)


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
