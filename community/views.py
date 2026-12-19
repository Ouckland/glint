from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import (
    BooleanField,
    Count,
    Exists,
    Max,
    OuterRef,
    Prefetch,
    Q,
    Value,
)
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from community.forms import (
    DeveloperProfileForm,
    ProjectDirectoryForm,
    ProjectPublicationForm,
    ProjectReportForm,
)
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


def _unique_public_slug(title):
    base = slugify(title)[:140] or "project"
    slug = base
    suffix = 2
    while ProjectPublication.objects.filter(slug=slug).exists():
        suffix_text = f"-{suffix}"
        slug = f"{base[:160 - len(suffix_text)]}{suffix_text}"
        suffix += 1
    return slug


def _public_projects(user=None):
    projects = (
        ProjectPublication.objects.filter(
            publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
            project__owner__isnull=False,
            project__owner__community_profile__is_public=True,
        )
        .select_related(
            "project",
            "project__owner",
            "project__owner__community_profile",
            "category",
        )
        .prefetch_related("technologies")
        .annotate(like_count=Count("likes", distinct=True))
    )
    if user is not None and user.is_authenticated:
        projects = projects.annotate(
            is_liked=Exists(
                ProjectLike.objects.filter(
                    publication_id=OuterRef("pk"),
                    user_id=user.pk,
                )
            ),
            is_bookmarked=Exists(
                ProjectBookmark.objects.filter(
                    publication_id=OuterRef("pk"),
                    user_id=user.pk,
                )
            ),
        )
    else:
        projects = projects.annotate(
            is_liked=Value(False, output_field=BooleanField()),
            is_bookmarked=Value(False, output_field=BooleanField()),
        )
    return projects


def _public_categories():
    visibility = Q(
        publications__publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        publications__project__owner__isnull=False,
        publications__project__owner__community_profile__is_public=True,
    )
    return (
        Category.objects.filter(is_active=True)
        .annotate(project_count=Count("publications", filter=visibility, distinct=True))
        .filter(project_count__gt=0)
        .order_by("name")
    )


def _public_technologies():
    visibility = Q(
        publications__publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        publications__project__owner__isnull=False,
        publications__project__owner__community_profile__is_public=True,
    )
    return (
        Technology.objects.filter(publications__isnull=False)
        .annotate(
            project_count=Count("publications", filter=visibility, distinct=True)
        )
        .filter(project_count__gt=0)
        .order_by("name")
    )


def _has_public_likes():
    return ProjectLike.objects.filter(
        publication__publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        publication__project__owner__isnull=False,
        publication__project__owner__community_profile__is_public=True,
    ).exists()


def _query_without(querydict, *keys):
    params = querydict.copy()
    for key in keys:
        params.pop(key, None)
    return params.urlencode()


def discovery_home(request):
    projects = _public_projects(request.user)
    recent_projects = projects.order_by("-published_at", "-pk")[:10]
    trending_since = timezone.now() - timedelta(days=7)
    trending_projects = (
        projects.filter(
            likes__created_at__gte=trending_since,
        )
        .annotate(
            recent_support_count=Count("likes", filter=Q(likes__created_at__gte=trending_since), distinct=True)
        )
        .filter(recent_support_count__gt=0)
        .order_by("-recent_support_count", "-published_at", "-pk")[:3]
    )
    has_popular = projects.filter(like_count__gt=0).exists()
    popular_projects = (
        projects.filter(like_count__gt=0)
        .order_by("-like_count", "-published_at", "-pk")[:6]
        if has_popular
        else []
    )
    active_feed = (
        "popular"
        if request.GET.get("sort") == "popular" and has_popular
        else "recent"
    )
    return render(
        request,
        "community/discover.html",
        {
            "active_feed": active_feed,
            "feed_projects": (
                popular_projects if active_feed == "popular" else recent_projects
            ),
            "recent_projects": recent_projects,
            "popular_projects": popular_projects,
            "trending_projects": trending_projects,
            "categories": _public_categories()[:8],
            "technologies": _public_technologies()[:12],
            "has_popular": has_popular,
        },
    )


def project_directory(request):
    include_popular = _has_public_likes()
    form = ProjectDirectoryForm(
        request.GET if request.GET else None,
        include_popular=include_popular,
    )
    projects = _public_projects(request.user)
    filters = {}
    if form.is_bound and form.is_valid():
        filters = form.cleaned_data
    if filters:
        if filters.get("q"):
            query = filters["q"]
            projects = projects.filter(
                Q(title__icontains=query)
                | Q(short_description__icontains=query)
                | Q(description__icontains=query)
                | Q(project__owner__username__icontains=query)
                | Q(project__owner__community_profile__handle__icontains=query)
                | Q(
                    project__owner__community_profile__display_name__icontains=query
                )
                | Q(technologies__name__icontains=query)
                | Q(category__name__icontains=query)
            ).distinct()
        if filters.get("category"):
            projects = projects.filter(category__slug=filters["category"])
        if filters.get("technology"):
            projects = projects.filter(technologies__slug=filters["technology"])
        if filters.get("status"):
            projects = projects.filter(project_status=filters["status"])

    sort = filters.get("sort") or "recent"
    if sort == "updated":
        projects = projects.order_by("-updated_at", "-published_at", "-pk")
    elif sort == "popular" and include_popular:
        projects = projects.order_by("-like_count", "-published_at", "-pk")
    else:
        sort = "recent"
        projects = projects.order_by("-published_at", "-pk")

    page = Paginator(projects, 12).get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)
    return render(
        request,
        "community/project_directory.html",
        {
            "form": form,
            "page": page,
            "query_params": query_params.urlencode(),
            "feed_query_params": _query_without(request.GET, "sort", "page"),
            "clear_search_params": _query_without(request.GET, "q", "page"),
            "sort": sort,
            "include_popular": include_popular,
        },
    )


def developer_list(request):
    public_projects = (
        Project.objects.filter(
            community_publication__publication_status=(
                ProjectPublication.PublicationStatus.PUBLISHED
            )
        )
        .select_related("community_publication")
        .order_by("-community_publication__published_at", "-pk")
    )
    profiles = (
        DeveloperProfile.objects.filter(is_public=True, handle__isnull=False)
        .select_related("user")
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
        .prefetch_related(
            "technologies",
            Prefetch(
                "user__owned_projects",
                queryset=public_projects,
                to_attr="community_public_projects",
            ),
        )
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
    projects = _public_projects(request.user).filter(
        project__owner=profile.user
    ).order_by("-published_at", "-updated_at")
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
    publication = get_object_or_404(_public_projects(request.user), slug=slug)
    report_form = ProjectReportForm() if request.user.is_authenticated else None
    related_projects = _public_projects(request.user).exclude(pk=publication.pk)
    if publication.category_id:
        related_projects = related_projects.filter(category_id=publication.category_id)
    else:
        related_projects = related_projects.filter(
            technologies__in=publication.technologies.all()
        ).distinct()
    return render(
        request,
        "community/project_detail.html",
        {
            "publication": publication,
            "preview": False,
            "related_projects": related_projects[:3],
            "report_form": report_form,
        },
    )


@login_required
def bookmarked_projects(request):
    projects = (
        _public_projects(request.user)
        .filter(bookmarks__user=request.user)
        .annotate(
            saved_at=Max(
                "bookmarks__created_at",
                filter=Q(bookmarks__user=request.user),
            )
        )
        .order_by("-saved_at", "-published_at")
    )
    page = Paginator(projects, 12).get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)
    return render(
        request,
        "community/bookmarks.html",
        {"page": page, "query_params": query_params.urlencode()},
    )


@login_required
def notifications(request):
    notifications = CommunityNotification.objects.filter(
        recipient=request.user
    ).select_related("actor", "publication")
    page = Paginator(notifications, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "community/notifications.html",
        {"page": page},
    )


@login_required
@require_POST
def mark_notifications_read(request):
    CommunityNotification.objects.filter(
        recipient=request.user,
        read_at__isnull=True,
    ).update(read_at=timezone.now())
    messages.success(request, "Notifications marked as read.")
    return redirect("community:notifications")


@login_required
@require_POST
def report_project(request, slug):
    publication = get_object_or_404(
        _public_projects(request.user),
        slug=slug,
    )
    if publication.project.owner_id == request.user.pk:
        messages.error(request, "You cannot report your own project.")
        return redirect("community:project_detail", slug=slug)
    if ProjectReport.objects.filter(
        reporter=request.user,
        publication=publication,
        status=ProjectReport.Status.PENDING,
    ).exists():
        messages.info(request, "Your report is already awaiting review.")
        return redirect("community:project_detail", slug=slug)
    form = ProjectReportForm(request.POST)
    if form.is_valid():
        report = form.save(commit=False)
        report.reporter = request.user
        report.publication = publication
        report.save()
        messages.success(request, "Report submitted for moderator review.")
    else:
        for error in form.errors.values():
            messages.error(request, " ".join(error))
    return redirect("community:project_detail", slug=slug)


def _expects_json(request):
    return "application/json" in request.headers.get("Accept", "")


def _interaction_login_url(request):
    query = urlencode({"next": request.get_full_path()})
    return f"{reverse('accounts:login')}?{query}"


def _interaction_error(request, message, status, publication=None):
    if _expects_json(request):
        response_data = {"error": message}
        if status == 401:
            response_data["login_url"] = _interaction_login_url(request)
        return JsonResponse(response_data, status=status)
    messages.error(request, message)
    target = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        target = (
            reverse("community:project_detail", args=[publication.slug])
            if publication
            else reverse("community:home")
        )
    return redirect(target)


def _interaction_success(request, publication, active, count, label):
    if _expects_json(request):
        return JsonResponse(
            {
                "active": active,
                "count": count,
                "message": label,
            }
        )
    messages.success(request, label)
    target = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        target,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        target = reverse("community:project_detail", args=[publication.slug])
    return redirect(target)


def _get_engagement_project(slug):
    return get_object_or_404(
        ProjectPublication.objects.select_related(
            "project",
            "project__owner",
        ),
        slug=slug,
        publication_status=ProjectPublication.PublicationStatus.PUBLISHED,
        project__owner__isnull=False,
        project__owner__community_profile__is_public=True,
    )


@require_POST
def toggle_project_like(request, slug):
    if not request.user.is_authenticated:
        return _interaction_error(
            request,
            "Sign in to support projects.",
            401,
        )
    publication = _get_engagement_project(slug)
    action = request.POST.get("action")
    if action not in {"like", "unlike"}:
        return _interaction_error(request, "Invalid support action.", 400, publication)
    if action == "like":
        if publication.project.owner_id == request.user.pk:
            return _interaction_error(
                request,
                "You cannot support your own project.",
                403,
                publication,
            )
        _, created = ProjectLike.objects.get_or_create(
            user=request.user,
            publication=publication,
        )
        if created:
            CommunityNotification.objects.get_or_create(
                recipient=publication.project.owner,
                actor=request.user,
                publication=publication,
                notification_type=CommunityNotification.NotificationType.PROJECT_SUPPORT,
            )
    else:
        ProjectLike.objects.filter(
            user=request.user,
            publication=publication,
        ).delete()
        CommunityNotification.objects.filter(
            recipient=publication.project.owner,
            actor=request.user,
            publication=publication,
            notification_type=CommunityNotification.NotificationType.PROJECT_SUPPORT,
        ).delete()
    active = ProjectLike.objects.filter(
        user=request.user,
        publication=publication,
    ).exists()
    count = ProjectLike.objects.filter(publication=publication).count()
    return _interaction_success(
        request,
        publication,
        active,
        count,
        "Support added." if active else "Support removed.",
    )


@require_POST
def toggle_project_bookmark(request, slug):
    if not request.user.is_authenticated:
        return _interaction_error(
            request,
            "Sign in to save projects.",
            401,
        )
    publication = _get_engagement_project(slug)
    action = request.POST.get("action")
    if action not in {"bookmark", "unbookmark"}:
        return _interaction_error(
            request,
            "Invalid bookmark action.",
            400,
            publication,
        )
    if action == "bookmark":
        ProjectBookmark.objects.get_or_create(
            user=request.user,
            publication=publication,
        )
    else:
        ProjectBookmark.objects.filter(
            user=request.user,
            publication=publication,
        ).delete()
    active = ProjectBookmark.objects.filter(
        user=request.user,
        publication=publication,
    ).exists()
    return _interaction_success(
        request,
        publication,
        active,
        0,
        "Project saved." if active else "Project removed from saved projects.",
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
