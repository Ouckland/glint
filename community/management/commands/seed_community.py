from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import AccountProfile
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
from projects.models import Project


DEMO_PASSWORD = "glint-community-demo-2026"


class Command(BaseCommand):
    help = "Create idempotent demo content for the Community UI (DEBUG only)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=DEMO_PASSWORD,
            help="Password assigned to the demo accounts (DEBUG only).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Community demo data can only be seeded when DEBUG=True."
            )

        password = options["password"]
        if len(password) < 12:
            raise CommandError("The demo password must be at least 12 characters.")

        categories = self._seed_categories()
        technologies = self._seed_technologies()
        users = self._seed_users(password)
        publications = self._seed_projects(users, categories, technologies)
        self._seed_engagement(users, publications)

        self.stdout.write(self.style.SUCCESS("Community demo data is ready."))
        self.stdout.write("Sign in with any of these demo accounts:")
        for username, email in (
            ("glint-demo-ava", "ava@community-demo.invalid"),
            ("glint-demo-noah", "noah@community-demo.invalid"),
            ("glint-demo-rio", "rio@community-demo.invalid"),
            ("glint-demo-visitor", "visitor@community-demo.invalid"),
        ):
            self.stdout.write(f"  {email}  (username: {username})")
        self.stdout.write(f"Password: {password}")
        self.stdout.write(
            "The Ava account has notifications; Visitor has saved projects and a report."
        )

    def _seed_users(self, password):
        User = get_user_model()
        user_data = {
            "glint-demo-ava": {
                "email": "ava@community-demo.invalid",
                "handle": "demo-ava",
                "name": "Ava Chen",
                "bio": "Designing small, thoughtful tools for the open web.",
                "location": "Vancouver, BC",
                "technologies": ["Python", "Django", "PostgreSQL"],
            },
            "glint-demo-noah": {
                "email": "noah@community-demo.invalid",
                "handle": "demo-noah",
                "name": "Noah Williams",
                "bio": "Building useful software and sharing the process.",
                "location": "Austin, TX",
                "technologies": ["TypeScript", "JavaScript"],
            },
            "glint-demo-rio": {
                "email": "rio@community-demo.invalid",
                "handle": "demo-rio",
                "name": "Rio Patel",
                "bio": "Making calm interfaces for everyday work.",
                "location": "London, UK",
                "technologies": ["Python", "React"],
            },
            "glint-demo-visitor": {
                "email": "visitor@community-demo.invalid",
                "handle": "demo-visitor",
                "name": "Community Visitor",
                "bio": "Collecting interesting independent projects.",
                "location": "",
                "technologies": ["Django"],
            },
        }
        users = {}
        for username, profile_data in user_data.items():
            user, _ = User._default_manager.get_or_create(
                username=username,
                defaults={
                    "email": profile_data["email"],
                    "is_active": True,
                },
            )
            user.email = profile_data["email"]
            user.is_active = True
            user.set_password(password)
            user.save(update_fields=["email", "is_active", "password"])
            AccountProfile.objects.update_or_create(
                user=user,
                defaults={"email_verified": True},
            )
            profile, _ = DeveloperProfile.objects.get_or_create(user=user)
            profile.handle = profile_data["handle"]
            profile.display_name = profile_data["name"]
            profile.bio = profile_data["bio"]
            profile.location = profile_data["location"]
            profile.is_public = username != "glint-demo-visitor"
            profile.save()
            profile.technologies.set(
                Technology.objects.filter(
                    slug__in=[
                        self._slug(name)
                        for name in profile_data["technologies"]
                    ]
                )
            )
            users[username] = user
        return users

    def _seed_categories(self):
        data = (
            ("Developer tools", "developer-tools"),
            ("Design", "design"),
            ("Open source", "open-source"),
            ("Productivity", "productivity"),
        )
        categories = {}
        for name, slug in data:
            category, _ = Category.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "is_active": True},
            )
            categories[slug] = category
        return categories

    def _seed_technologies(self):
        names = (
            "Django",
            "Python",
            "PostgreSQL",
            "TypeScript",
            "JavaScript",
            "React",
        )
        technologies = {}
        for name in names:
            slug = self._slug(name)
            technology, _ = Technology.objects.get_or_create(
                slug=slug,
                defaults={"name": name},
            )
            technologies[name] = technology
        return technologies

    def _seed_projects(self, users, categories, technologies):
        now = timezone.now()
        project_data = (
            {
                "slug": "tiny-atlas",
                "title": "Tiny Atlas",
                "description": "A little map for collecting places worth returning to.",
                "owner": "glint-demo-ava",
                "category": "design",
                "technologies": ["Python", "Django"],
                "status": ProjectPublication.ProjectStatus.LAUNCHED,
                "published_days_ago": 2,
            },
            {
                "slug": "shipshape",
                "title": "Shipshape",
                "description": "A lightweight release checklist for small teams.",
                "owner": "glint-demo-noah",
                "category": "developer-tools",
                "technologies": ["TypeScript", "JavaScript"],
                "status": ProjectPublication.ProjectStatus.BUILDING,
                "published_days_ago": 4,
            },
            {
                "slug": "garden-log",
                "title": "Garden Log",
                "description": "A calm place to track what is growing at home.",
                "owner": "glint-demo-rio",
                "category": "productivity",
                "technologies": ["React", "JavaScript"],
                "status": ProjectPublication.ProjectStatus.BUILDING,
                "published_days_ago": 6,
            },
            {
                "slug": "open-source-starter",
                "title": "Open Source Starter",
                "description": "A friendly starting point for your next public repo.",
                "owner": "glint-demo-ava",
                "category": "open-source",
                "technologies": ["Python", "Django", "PostgreSQL"],
                "status": ProjectPublication.ProjectStatus.LAUNCHED,
                "published_days_ago": 18,
            },
            {
                "slug": "focus-window",
                "title": "Focus Window",
                "description": "A small timer that helps make room for focused work.",
                "owner": "glint-demo-noah",
                "category": "productivity",
                "technologies": ["TypeScript", "React"],
                "status": ProjectPublication.ProjectStatus.ARCHIVED,
                "published_days_ago": 32,
            },
            {
                "slug": "query-garden",
                "title": "Query Garden",
                "description": "Save useful database queries and the context around them.",
                "owner": "glint-demo-rio",
                "category": "developer-tools",
                "technologies": ["Python", "PostgreSQL"],
                "status": ProjectPublication.ProjectStatus.BUILDING,
                "published_days_ago": 1,
            },
        )
        publications = {}
        for data in project_data:
            owner = users[data["owner"]]
            project, _ = Project.objects.update_or_create(
                slug=f"community-demo-{data['slug']}",
                defaults={
                    "owner": owner,
                    "name": data["title"],
                    "description": data["description"],
                    "language": data["technologies"][0],
                },
            )
            publication, _ = ProjectPublication.objects.update_or_create(
                project=project,
                defaults={
                    "title": data["title"],
                    "slug": f"demo-{data['slug']}",
                    "short_description": data["description"],
                    "description": (
                        f"{data['description']} This sample listing is seeded "
                        "for local Community review."
                    ),
                    "website_url": f"https://example.com/{data['slug']}",
                    "category": categories[data["category"]],
                    "project_status": data["status"],
                    "publication_status": (
                        ProjectPublication.PublicationStatus.PUBLISHED
                    ),
                    "published_at": now - timedelta(days=data["published_days_ago"]),
                },
            )
            publication.technologies.set(
                [technologies[name] for name in data["technologies"]]
            )
            publications[data["slug"]] = publication

        draft_project, _ = Project.objects.update_or_create(
            slug="community-demo-private-draft",
            defaults={
                "owner": users["glint-demo-ava"],
                "name": "Private Studio Draft",
                "description": "A draft to preview the Studio publishing experience.",
                "language": "Python",
            },
        )
        draft, _ = ProjectPublication.objects.update_or_create(
            project=draft_project,
            defaults={
                "title": "Private Studio Draft",
                "slug": "demo-private-studio-draft",
                "short_description": "A draft visible only to its owner.",
                "description": "Use this for reviewing the private publish preview.",
                "category": categories["developer-tools"],
                "project_status": ProjectPublication.ProjectStatus.BUILDING,
                "publication_status": ProjectPublication.PublicationStatus.DRAFT,
                "published_at": None,
            },
        )
        draft.technologies.set([technologies["Python"], technologies["Django"]])
        publications["private-studio-draft"] = draft
        return publications

    def _seed_engagement(self, users, publications):
        support_plan = (
            ("tiny-atlas", "glint-demo-noah", 1),
            ("tiny-atlas", "glint-demo-rio", 3),
            ("shipshape", "glint-demo-ava", 2),
            ("shipshape", "glint-demo-visitor", 4),
            ("garden-log", "glint-demo-visitor", 5),
            ("open-source-starter", "glint-demo-noah", 16),
            ("query-garden", "glint-demo-ava", 1),
        )
        now = timezone.now()
        for slug, actor_name, days_ago in support_plan:
            publication = publications[slug]
            actor = users[actor_name]
            like, _ = ProjectLike.objects.get_or_create(
                user=actor,
                publication=publication,
            )
            ProjectLike.objects.filter(pk=like.pk).update(
                created_at=now - timedelta(days=days_ago)
            )
            if publication.project.owner_id != actor.pk:
                CommunityNotification.objects.get_or_create(
                    recipient=publication.project.owner,
                    actor=actor,
                    publication=publication,
                    notification_type=(
                        CommunityNotification.NotificationType.PROJECT_SUPPORT
                    ),
                    defaults={
                        "created_at": now - timedelta(days=days_ago),
                    },
                )

        visitor = users["glint-demo-visitor"]
        for slug in ("tiny-atlas", "shipshape", "query-garden"):
            ProjectBookmark.objects.get_or_create(
                user=visitor,
                publication=publications[slug],
            )

        ProjectReport.objects.get_or_create(
            reporter=visitor,
            publication=publications["garden-log"],
            reason=ProjectReport.Reason.OTHER,
            defaults={"details": "Seeded demo report for the moderation queue."},
        )

    @staticmethod
    def _slug(value):
        return value.lower().replace(" ", "-")
