from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify

from projects.forms import ProjectCreateForm, ProjectEditForm
from projects.models import Project
from projects.services.github import (
    GitHubRepositoryError,
    GitHubRepositoryService,
    synchronize_project,
)
from widgets.models import WidgetEvent


def _unique_slug(name):
    base = slugify(name)[:220] or "project"
    slug = base
    suffix = 1
    while Project.objects.filter(slug=slug).exists():
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


@login_required
def project_list(request):
    projects = (
        Project.objects.filter(owner=request.user)
        .prefetch_related("widgets")
        .order_by("-updated_at")
    )
    return render(
        request,
        "studio/projects/list.html",
        {"projects": projects},
    )


@login_required
def project_add(request):
    form = ProjectCreateForm(request.POST or None, owner=request.user)
    if request.method == "POST" and form.is_valid():
        repository_url = form.cleaned_data["repository_url"]
        try:
            from projects.github import parse_github_repository_url

            owner, repository = parse_github_repository_url(repository_url)
            metadata = GitHubRepositoryService().get_repository(owner, repository)
            with transaction.atomic():
                project = Project(
                    owner=request.user,
                    name=metadata["name"],
                    slug=_unique_slug(metadata["name"]),
                    repository_url=metadata["repository_url"],
                    github_owner=owner.lower(),
                    github_repo=repository.lower(),
                    description=metadata["description"],
                    language=metadata["language"],
                    star_count=metadata["star_count"],
                    last_synced_at=timezone.now(),
                )
                project.save()
            messages.success(request, "Project added.")
            return redirect("projects:studio_project", project_id=project.pk)
        except GitHubRepositoryError as exc:
            messages.error(request, str(exc))
        except IntegrityError:
            form.add_error(
                "repository_url",
                "You already added this repository.",
            )

    return render(
        request,
        "studio/projects/add.html",
        {"form": form},
    )


@login_required
def project_detail(request, project_id):
    project = get_object_or_404(
        Project.objects.prefetch_related("widgets"),
        pk=project_id,
        owner=request.user,
    )
    return render(
        request,
        "studio/projects/detail.html",
        {"project": project, "widgets": project.widgets.all()},
    )


@login_required
def project_edit(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    form = ProjectEditForm(request.POST or None, instance=project)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Project updated.")
        return redirect("projects:studio_project", project_id=project.pk)
    return render(
        request,
        "studio/projects/edit.html",
        {"form": form, "project": project},
    )


@login_required
def project_refresh(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    if request.method != "POST":
        return redirect("projects:studio_project", project_id=project.pk)
    try:
        synchronize_project(project, force=True)
        messages.success(request, "GitHub metadata refreshed.")
    except GitHubRepositoryError as exc:
        messages.error(request, str(exc))
    return redirect("projects:studio_project", project_id=project.pk)


@login_required
def project_delete(request, project_id):
    project = get_object_or_404(Project, pk=project_id, owner=request.user)
    widget_count = project.widgets.count()
    event_count = WidgetEvent.objects.filter(widget__project=project).count()
    if request.method == "POST":
        project.delete()
        messages.success(request, "Project deleted.")
        return redirect("projects:studio_projects")
    return render(
        request,
        "studio/projects/delete.html",
        {
            "project": project,
            "widget_count": widget_count,
            "event_count": event_count,
        },
    )
