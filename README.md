# Glint

**Give your work its moment.**

Glint is a developer-focused project support platform that helps developers showcase their work, encourage genuine community support, and discover interesting projects from other developers.

It combines an embeddable project-support widget with a community-driven project discovery platform.

The goal is simple: make it easier for developers to share what they build, receive recognition for their work, and connect with people who appreciate and support their projects.

---

## The Vision

Great projects deserve to be discovered.

Many developers build useful tools, applications, libraries, and open-source projects but struggle to get them noticed beyond their immediate networks.

Glint aims to bridge that gap by providing two connected experiences:

- **Project Support:** A lightweight, customizable widget developers can embed into their websites and applications to encourage visitors to support their projects.
- **Project Discovery:** A community where developers can showcase repositories, explore other people's work, exchange feedback, and discover interesting projects.

Over time, Glint will also provide a centralized workspace for managing projects, configuring widgets, and understanding community engagement.

## Core Products

### 1. Glint Widget

The primary product and first development priority.

A framework-independent, embeddable widget that developers can integrate into their websites and projects.

Planned capabilities:

- GitHub repository star button.
- Live GitHub star count.
- Customizable messages and button labels.
- Light and dark themes.
- Inline and floating widget layouts.
- Simple script-based installation.
- Multiple project support.
- Extensible support actions for future integrations.

The widget will be designed to work independently of the Glint community platform.

### 2. Glint Discover

A community-driven space for developers to showcase and discover projects.

Planned capabilities:

- Public developer profiles.
- GitHub repository submissions.
- Project discovery and exploration.
- Search and technology-based filtering.
- Project categories and tags.
- Community feedback and discussions.
- Featured projects and weekly showcases.

### 3. Glint Studio

A centralized workspace for developers using Glint.

Planned capabilities:

- Manage multiple projects.
- Configure and customize widgets.
- Generate installation snippets.
- Monitor widget impressions and clicks.
- Track repository star-count history.
- View project engagement analytics.

---

## Development roadmap

Glint uses one Django monolith and shared project/widget data.

| Target | Focus | Status |
|---|---|---|
| 1 | Glint Widget and supporting API | Implemented; live readiness requires final verification |
| 2 | Glint Studio private management workspace | Next |
| 3 | Glint Community discovery and engagement | Future |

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
- Render
- WhiteNoise

The widget will remain framework-independent, allowing developers to integrate it into applications built with different frontend and backend technologies.

---

## Architecture

Glint will use a modular Django architecture with the embeddable widget operating as an independent frontend component.

```text
glint/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── accounts/
│   ├── models.py
│   ├── views.py
│   ├── services.py
│   └── serializers.py
│
├── projects/
│   ├── models.py
│   ├── views.py
│   ├── services.py
│   ├── serializers.py
│   └── github.py
│
├── community/
│   ├── models.py
│   ├── views.py
│   ├── services.py
│   └── serializers.py
│
├── analytics/
│   ├── models.py
│   ├── views.py
│   ├── services.py
│   └── serializers.py
│
├── templates/
│
├── static/
│   └── glint/
│       ├── widget.js
│       └── widget.css
│
├── manage.py
└── requirements.txt
```

The application will initially be organized around four Django apps:

- `accounts`: Developer authentication and profiles.
- `projects`: Repository registration, GitHub integration, and project management.
- `community`: Project discovery and community interactions.
- `analytics`: Widget events and project engagement metrics.

The architecture may evolve as the product grows.

---

## Widget Integration

Glint aims to make installation as simple as adding a script to an existing website.

Example of the intended integration experience:

```html
<script
  src="https://your-glint-domain.com/widget.js"
  data-project="YOUR_PROJECT_ID"
  defer
></script>
```

The widget will retrieve its configuration from the Glint API and render the appropriate support interface.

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

Phase 1 Django foundation and Phase 2 GitHub repository integration are implemented. The project model and GitHub metadata synchronization are available for local development and Django admin. Widget configuration and widget rendering are not implemented yet.

Repository metadata is synchronized on demand or when `last_synced_at` exceeds the configured refresh interval. Failures preserve the last successful stored metadata.

### Phase 2 configuration

| Variable | Description | Default |
|---|---|---|
| `GITHUB_TOKEN` | Optional server-side GitHub API token | Empty |
| `GITHUB_API_TIMEOUT` | GitHub request timeout in seconds | `10` |
| `GITHUB_REFRESH_INTERVAL_MINUTES` | Cached metadata refresh interval | `60` |

Never expose `GITHUB_TOKEN` to browser code. Tests use mocked GitHub HTTP responses and do not require a live GitHub connection.

### Phase 3 public widget API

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

Run the Django foundation and Phase 2 tests with:

```text
python manage.py check
python manage.py test --settings=config.test_settings
```

Development uses SQLite automatically when `DEBUG=True`. Production uses PostgreSQL and requires a valid `DATABASE_URL` with `DEBUG=False`.

Authenticated Studio analytics are available at:

- `/studio/app/widgets/analytics/`
- `/studio/app/projects/<project-id>/analytics/`
- `/studio/app/widgets/<widget-id>/analytics/`

Analytics supports optional `from=YYYY-MM-DD` and `to=YYYY-MM-DD` query parameters.

## Render deployment

Set the service to:

- **Build command:** `bash build.sh`
- **Start command:** `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`

Configure at least:

- `SECRET_KEY`: a unique high-entropy production secret
- `DEBUG=False`
- `DATABASE_URL`: the Render PostgreSQL connection URL
- `ALLOWED_HOSTS`: comma-separated hostnames, without URL schemes
- `CORS_ALLOWED_ORIGINS`: exact origins permitted to use the public API
- `CSRF_TRUSTED_ORIGINS`: exact HTTPS origins for trusted admin/CSRF use
- `SECURE_SSL_REDIRECT=True`
- `SESSION_COOKIE_SECURE=True`
- `CSRF_COOKIE_SECURE=True`
- Optional GitHub and throttle settings documented above

Do not commit `.env` or production credentials. Render must provide `PORT` to Gunicorn. Static files are collected by `build.sh` and served through WhiteNoise.

---

## Contributing

Glint is being developed with the goal of becoming a useful tool for the developer community.

Contribution guidelines, development instructions, and issue templates will be introduced as the project becomes ready for external contributions.

---

## License

License information will be added before the first public release.

---

**Glint — Give your work its moment.**
