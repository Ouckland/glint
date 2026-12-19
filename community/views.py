from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify

from community.forms import DeveloperProfileForm, ProjectPublicationForm
from community.models import DeveloperProfile, ProjectPublication
from projects.models import Project


def _unique_public_slug(title):
    base = slugify(title)[:140] or "project"
    slug = base
    suffix = 2
    while ProjectPublication.objects.filter(slug=slug).exists():
        suffix_text = f"-{suffix}"
        slug = f"{base[:160 - len(suffix_text)]}{suffix_text}"
        suffix += 1
    return slug


def developer_list(request):
    profiles = (
        DeveloperProfile.objects.filter(is_public=True, handle__isnull=False)
        .annotate(
            published_project_count=Count(
                "user__owned_projects__community_publication",
                filter=Q(
                    user__owned_projects__community_publication__publication_status=(
                        ProjectPublication.PublicationStatus.PUBLISHED
                    )
                ),
                distinct=True,
            )
        )
        .prefetch_related("technologies")
        .order_by("handle")
    )
    page = Paginator(profiles, 24).get_page(request.GET.get("page"))
    return render(request, "community/developer_list.html", {"page": page})


def developer_detail(request, handle):
    profile = get_object_or_404(
        DeveloperProfile.objects.select_related("user").prefetch_related(
            "technologies"
        ),
        handle=handle,
        is_public=True,
    )
    projects = (
        ProjectPublication.objects.filter(
            project__owner=profile.user,
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        )
        .select_related("project", "category")
        .prefetch_related("technologies")
        .order_by("-published_at", "-updated_at")
    )
    return render(
        request,
        "community/developer_detail.html",
        {"profile": profile, "projects": projects},
    )


@login_required
def profile_edit(request):
    profile, _ = DeveloperProfile.objects.get_or_create(user=request.user)
    form = DeveloperProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=profile,
    )
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                profile = form.save()
        except IntegrityError:
            form.add_error(
                "handle",
                "That handle is already in use. Choose another one.",
            )
        else:
            messages.success(request, "Developer profile saved.")
            if profile.is_public:
                return redirect(
                    "community:developer_detail",
                    handle=profile.handle,
                )
            return redirect("community:profile_edit")
    return render(
        request,
        "community/profile_edit.html",
        {"form": form, "profile": profile},
    )


def project_detail(request, slug):
    publication = get_object_or_404(
        ProjectPublication.objects.select_related(
            "project",
            "project__owner",
            "project__owner__community_profile",
            "category",
        )
        .prefetch_related("technologies"),
        slug=slug,
        publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        project__owner__isnull=False,
        project__owner__community_profile__is_public=True,
    )
    return render(
        request,
        "community/project_detail.html",
        {"publication": publication, "preview": False},
    )


@login_required
def manage_project(request, project_id):
    project = get_object_or_404(
        Project.objects.select_related("owner"),
        pk=project_id,
        owner=request.user,
    )
    profile, _ = DeveloperProfile.objects.get_or_create(user=request.user)
    publication = ProjectPublication.objects.filter(project=project).first()
    if publication is None:
        publication = ProjectPublication(
            project=project,
            title=project.name,
            slug=_unique_public_slug(project.name),
        )

    form = ProjectPublicationForm(
        request.POST or None,
        request.FILES or None,
        instance=publication,
    )
    if request.method == "POST":
        action = request.POST.get("action")
        if action not in {"save", "preview", "publish"}:
            form.add_error(None, "Choose a valid project action.")
        elif form.is_valid():
            if action == "publish" and not (profile.is_public and profile.handle):
                form.add_error(
                    None,
                    "Make your developer profile public before publishing a project.",
                )
            elif action == "preview" and publication.publication_status == (
                ProjectPublication.PublicationStatus.PUBLISHED
            ):
                form.add_error(
                    None,
                    "Published projects are already public. Use the public project link to preview them.",
                )
            else:
                publication = form.save(commit=False)
                publication.project = project
                if action == "publish":
                    publication.publication_status = (
                        ProjectPublication.PublicationStatus.PUBLISHED
                    )
                    publication.published_at = (
                        publication.published_at or timezone.now()
                    )
                elif not publication.pk:
                    publication.publication_status = (
                        ProjectPublication.PublicationStatus.DRAFT
                    )
                try:
                    with transaction.atomic():
                        publication.save()
                        form.assign_technologies(publication)
                except ValidationError as exc:
                    if hasattr(exc, "error_dict"):
                        for field, errors in exc.error_dict.items():
                            form_field = field if field in form.fields else None
                            for error in errors:
                                form.add_error(form_field, error)
                    else:
                        form.add_error(None, exc)
                except IntegrityError:
                    form.add_error(
                        "slug",
                        "That Community project URL is already in use.",
                    )
                else:
                    if action == "preview":
                        return redirect(
                            "community_studio:project_preview",
                            project_id=project.pk,
                        )
                    if action == "publish":
                        messages.success(request, "Project published to Community.")
                        return redirect(
                            "community:project_detail",
                            slug=publication.slug,
                        )
                    messages.success(request, "Community project details saved.")
                    return redirect(
                        "community_studio:manage_project",
                        project_id=project.pk,
                    )

    return render(
        request,
        "studio/community/project_form.html",
        {
            "form": form,
            "project": project,
            "publication": publication,
        },
    )


@login_required
def project_preview(request, project_id):
    publication = get_object_or_404(
        ProjectPublication.objects.select_related(
            "project",
            "project__owner",
            "project__owner__community_profile",
            "category",
        )
        .prefetch_related("technologies"),
        project_id=project_id,
        project__owner=request.user,
    )
    if publication.publication_status == ProjectPublication.PublicationStatus.PUBLISHED:
        return redirect("community:project_detail", slug=publication.slug)
    return render(
        request,
        "community/project_detail.html",
        {"publication": publication, "preview": True},
    )


@login_required
def unpublish_project(request, project_id):
    if request.method != "POST":
        return redirect(
            "community_studio:manage_project",
            project_id=project_id,
        )
    publication = get_object_or_404(
        ProjectPublication,
        project_id=project_id,
        project__owner=request.user,
    )
    if publication.publication_status == ProjectPublication.PublicationStatus.PUBLISHED:
        publication.publication_status = (
            ProjectPublication.PublicationStatus.UNPUBLISHED
        )
        publication.save(update_fields=["publication_status", "updated_at"])
        messages.success(
            request,
            "Project unpublished. Your Studio project and widgets are unchanged.",
        )
    return redirect(
        "community_studio:manage_project",
        project_id=project_id,
    )
