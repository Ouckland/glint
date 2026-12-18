# Glint Roadmap

Glint is one Django monolith with a shared PostgreSQL database and shared project/widget domain.

| Target | Name | Status |
|---|---|---|
| 1 | Widget | Core implementation present; live production readiness is not fully verified |
| 2 | Studio | Next development target |
| 3 | Community | Future; do not implement in Studio |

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

Studio should use Django authentication and templates. It should not create a second project or widget model.

## Target 3 — Community

Community is future public discovery and engagement functionality. It may consume published projects and public profiles, but it must not be required for a private project or Widget to exist.

The same project record may be later extended with publication/discovery fields. Community must not introduce a parallel project model.
