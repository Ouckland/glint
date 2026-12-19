# Glint Roadmap

Glint is one Django monolith with a shared PostgreSQL database and shared project/widget domain.

| Target | Name | Status |
|---|---|---|
| 1 | Widget | Implemented |
| 2 | Studio | Implemented |
| 3 | Community | Profiles, publishing, discovery, support, bookmarks, notifications, trending, and reporting/moderation implemented |

## Target 1 — Glint Widget

The Widget target provides GitHub repository registration, metadata synchronization, embeddable inline/floating widgets, public configuration APIs, and basic impressions/clicks.

The public widget API must remain independent of Studio authentication and must not expose private management data.

## Target 2 — Glint Studio

Studio is the private authenticated workspace for:

- managing projects;
- managing widget configurations;
- viewing widget analytics;
- obtaining embed snippets;
- synchronizing GitHub metadata.

Studio uses Django authentication and templates. It reuses the shared project and
widget records.

## Target 3 — Community

Community provides public developer profiles and opt-in project publications.
Profiles are private by default, and project publication requires both project
ownership and an explicitly public developer profile. Studio users can save
drafts, preview them privately, publish, and unpublish without affecting their
Widget configuration or analytics.

Community references shared `Project` records through a separate publication
record. Public discovery includes a project directory with bounded text search,
category, technology, and status filters, recent/updated/popularity sorting,
pagination, and project detail pages with related projects. Signed-in users can
support other developers' published projects and privately bookmark projects.
Unique constraints prevent duplicate likes or bookmarks; bookmarks and saved
project lists are private. Support activity creates notifications, weekly
trending uses recent support counts, and signed-in users can report projects
for review in Django admin. Comments and follows remain future work.
