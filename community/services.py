from django.db import IntegrityError, transaction
from django.utils.text import slugify

from community.models import Technology


MAX_TECHNOLOGIES_PER_PROFILE = 10
MAX_TECHNOLOGY_NAME_LENGTH = 60


def parse_technology_names(value):
    names = []
    seen = set()
    for candidate in value.replace("\n", ",").split(","):
        name = " ".join(candidate.split())
        key = name.casefold()
        if not name or key in seen:
            continue
        if len(name) > MAX_TECHNOLOGY_NAME_LENGTH:
            raise ValueError(
                f"Technology names must be {MAX_TECHNOLOGY_NAME_LENGTH} "
                "characters or shorter."
            )
        seen.add(key)
        names.append(name)
    if len(names) > MAX_TECHNOLOGIES_PER_PROFILE:
        raise ValueError(
            f"Choose no more than {MAX_TECHNOLOGIES_PER_PROFILE} technologies."
        )
    return names


def get_or_create_technologies(names):
    technologies = []
    for name in names:
        base_slug = slugify(name)[:80] or "technology"
        slug = base_slug
        suffix = 2
        while Technology.objects.filter(slug=slug).exclude(
            name__iexact=name
        ).exists():
            suffix_text = f"-{suffix}"
            slug = f"{base_slug[:80 - len(suffix_text)]}{suffix_text}"
            suffix += 1
        try:
            with transaction.atomic():
                technology, _ = Technology.objects.get_or_create(
                    slug=slug,
                    defaults={"name": name},
                )
        except IntegrityError:
            technology = Technology.objects.get(slug=slug)
        technologies.append(technology)
    return technologies
