# Glint

**Give your work its moment.**

Glint helps developers make useful projects easier to see, support, and understand.

Today, Glint includes an embeddable project-support widget, a private workspace for managing projects and widgets, and a Community for discovering and supporting published projects. Community publishing is opt-in; developer profiles are private by default.

Try Glint at [useglint.onrender.com](https://useglint.onrender.com).

The goal is simple: make it easier for developers to share what they build, receive recognition for their work, and connect with people who appreciate and support their projects.

---

## The Problem

Developers spend a lot of time building useful projects, but helping people discover, support, and understand that work is not always easy. Glint connects a lightweight support widget with project management and early Community publishing tools.

## Core Products

### Glint Widget

A framework-independent widget that can be embedded in existing websites. It supports inline and floating layouts, light and dark themes, customizable copy, GitHub repository links, star counts, and basic impression/click analytics.

### Glint Studio

A private workspace to manage projects and widgets, configure appearance, get embed snippets, and review engagement analytics. Projects may be created without GitHub; connecting a public repository is required to create a Widget.

### Glint Community

Community lets developers publish Studio projects to public profiles, and lets visitors browse, search, and filter published projects. Signed-in users can support projects, receive support notifications, privately save projects, and report projects for moderator review. Trending is based on recent support activity.

---

## Development roadmap

Glint uses one Django monolith and shared project/widget data.

| Target | Focus | Status |
|---|---|---|
| 1 | Glint Widget and supporting API | Implemented |
| 2 | Glint Studio private management workspace | Implemented |
| 3 | Glint Community | Profiles, publishing, project discovery, support, and private bookmarks implemented |

- [Revised roadmap](docs/GLINT_ROADMAP.md)
- [Shared architecture](docs/ARCHITECTURE.md)
- [Studio build specification](docs/studio/STUDIO_BUILD_SPEC.md)

## Technology Stack

### Backend
- Python
- Django
- Django REST Framework
- PostgreSQL

### Frontend
- Django Templates
- HTML5
- CSS3
- Vanilla JavaScript

### Widget
- Vanilla JavaScript
- CSS
- GitHub REST API

### Integrations and Infrastructure
- GitHub OAuth
- GitHub REST API
- Cloudflare R2 for production Community media
- Render
- WhiteNoise

The widget remains framework-independent, allowing developers to integrate it into applications built with different frontend and backend technologies.

---

## Architecture

Glint uses a modular Django architecture with the embeddable widget operating as an independent frontend component.

```text
glint/
├── config/
├── accounts/
├── projects/
├── widgets/
├── community/
├── templates/
├── static/
├── manage.py
└── requirements.txt
```

The application is organized around these Django apps:

- `accounts`: Authentication and account management.
- `projects`: Owned project records and optional GitHub integration.
- `widgets`: Embeddable widget configuration, APIs, and analytics.
- `community`: Public developer profiles and project publications.

The architecture may evolve as the product grows.

---

## Widget Integration

Add the container and production loader to an existing page:

```html
<script
  src="https://useglint.onrender.com/static/widgets/widget.js"
  data-glint-id="PUBLIC_WIDGET_ID"
  data-glint-position="floating"
  defer
></script>
```
For an inline widget, use `<div data-glint-widget="PUBLIC_WIDGET_ID"></div>` with the same script and omit the floating attributes.

Developers should not need to install a JavaScript framework, SDK, or additional dependencies.

---

## GitHub Integration

GitHub integration will provide repository information such as:

- Repository name and description.
- Repository URL.
- Primary programming language.
- Topics and metadata.
- Current star count.

Repository information and star counts will be cached to minimize unnecessary API requests.

Glint will not automatically star repositories on behalf of visitors. Visitors will always make the decision to star a repository through GitHub.

Widget impressions and clicks will be tracked separately from actual GitHub stars.

---

## Product Principles

Glint is being built around a few core principles:

1. **Developer-first:** Keep the experience useful and straightforward for developers.
2. **Framework-independent:** Make the widget accessible to developers regardless of their technology stack.
3. **Genuine recognition:** Encourage authentic project support rather than artificial star exchanges.
4. **Lightweight integration:** Make adding Glint to an existing project as simple as possible.
5. **Community-driven discovery:** Help developers find useful projects and connect with their creators.
6. **Extensible architecture:** Allow additional community-support features without rebuilding the core product.

---

## Current Status

The Widget and Studio are implemented. Community supports private-by-default developer profiles, owner-managed project drafts, previews, publication, and unpublishing, plus public project discovery with search, filters, sorting, and pagination. Signed-in users can support published projects, receive notifications, and privately bookmark them. Projects can be reported for review by moderators. Project pages use a separate publication record referencing the existing Studio project; comments and follows remain future work.

Repository metadata is synchronized on demand or when `last_synced_at` exceeds the configured refresh interval. Failures preserve the last successful stored metadata.

### GitHub integration configuration

| Variable | Description | Default |
|---|---|---|
| `GITHUB_TOKEN` | Optional server-side GitHub API token | Empty |
| `GITHUB_API_TIMEOUT` | GitHub request timeout in seconds | `10` |
| `GITHUB_REFRESH_INTERVAL_MINUTES` | Cached metadata refresh interval | `60` |

Never expose `GITHUB_TOKEN` to browser code. Tests use mocked GitHub HTTP responses and do not require a live GitHub connection.

### Public widget API

Retrieve an active widget configuration by public identifier:

```text
GET /api/v1/widgets/<public-id>/
```

Example response:

```json
{
  "project": {
    "name": "Example Project",
    "repository_url": "https://github.com/example/widget",
    "star_count": 42
  },
  "widget": {
    "position": "inline",
    "theme": "light",
    "message": "Enjoying this project?",
    "button_label": "Star on GitHub",
    "show_star_count": true
  }
}
```

Unknown, inactive, invalid, and project-less widgets return `404`. The public response contains only repository display data and widget configuration; it does not expose internal IDs, secrets, or private configuration.

### Widget embed

Inline:

```html
<div data-glint-widget="PUBLIC_WIDGET_ID"></div>
<script src="https://GLINT_HOST/static/widgets/widget.js" defer></script>
```

Floating:

```html
<script
  src="https://GLINT_HOST/static/widgets/widget.js"
  data-glint-id="PUBLIC_WIDGET_ID"
  data-glint-position="floating"
  defer
></script>
```

The loader retrieves configuration from `/api/v1/widgets/<public-id>/`, renders in Shadow DOM, and leaves the host page unaffected if the API or network request fails.

Widget impressions and button clicks are sent to `POST /api/v1/widgets/<public-id>/events/` as lightweight, non-blocking requests. The request body accepts `event_type` (`impression` or `click`) and `origin`, for example:

```json
{"event_type":"impression","origin":"https://example.com"}
```

The server stores a normalized origin hostname, not a full URL or IP address. Analytics has no anonymous read endpoint and widget tracking failures do not affect rendering.

Run system checks and the test suite with:

```text
python manage.py check
python manage.py test --settings=config.test_settings
```

Development uses SQLite automatically when `DEBUG=True`. Production uses PostgreSQL and requires a valid `DATABASE_URL` with `DEBUG=False`.

To populate a local Community with sample projects, builders, engagement,
notifications, bookmarks, and a moderation report, run:

```text
python manage.py migrate
python manage.py seed_community
```

The command is idempotent and only runs when `DEBUG=True`. It prints the
demo-account emails and password when it completes. Sign in as
`ava@community-demo.invalid` to view notifications, or
`visitor@community-demo.invalid` to view saved projects and a sample report.
The default demo password is `glint-community-demo-2026`; override it with
`--password` if desired. This command creates local sample data and is not for
production databases.

Authenticated Studio analytics are available at:

- `/studio/app/widgets/analytics/`
- `/studio/app/projects/<project-id>/analytics/`
- `/studio/app/widgets/<widget-id>/analytics/`

Analytics supports optional `from=YYYY-MM-DD` and `to=YYYY-MM-DD` query parameters.
For production media storage and the deployment environment, see the
[Render deployment guide](docs/RENDER_DEPLOYMENT.md).

## Render deployment

The root `render.yaml` configures a free Render web service using Neon for
PostgreSQL. See [the deployment guide](docs/RENDER_DEPLOYMENT.md) for Blueprint
setup, required environment variables, OAuth callback configuration, and the
safe initial-superuser workflow. Never commit `.env` or production credentials.

---

## Contributing

Glint is being developed with the goal of becoming a useful tool for the developer community.

Contributions are welcome. Please discuss substantial changes in an issue before opening a pull request, include focused tests for behavior changes, and run the checks described above.

---

## License

This project is licensed under the [GNU General Public License v3.0](LICENSE).

---

**Glint — Give your work its moment.**
