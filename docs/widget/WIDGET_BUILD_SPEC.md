# Glint Widget — Master Implementation Specification

**Product:** Glint  
**Tagline:** Give your work its moment.  
**Target:** 01 — Widget  
**Version:** 1.0  
**Status:** Ready for implementation

---

# 1. Product Overview

Glint Widget is an embeddable project-support widget that developers can install on their websites to encourage visitors to support their GitHub projects.

A developer registers a public GitHub repository with Glint, configures a widget, and receives a JavaScript embed snippet.

Visitors can then interact with the widget to visit and star the associated GitHub repository.

The widget must work independently of the website's frontend framework.

It must support:
- Plain HTML websites.
- Django applications.
- React applications.
- Vue applications.
- Next.js applications.
- Other websites capable of loading external JavaScript.

Glint Widget is the first and most important development target of the Glint platform.

## Product principle

The widget should be:
- Simple to install.
- Lightweight.
- Customizable.
- Responsive.
- Framework-independent.
- Visually isolated from the host website.
- Reliable even when Glint's API is unavailable.

---

# 2. Scope

## 2.1 Features included in the first release

1. GitHub repository registration.
2. GitHub repository metadata retrieval.
3. Cached GitHub star counts.
4. Widget configuration.
5. Public widget identifiers.
6. Inline widget placement.
7. Floating widget placement.
8. Light and dark themes.
9. Configurable messages and button labels.
10. Public widget configuration API.
11. Impression tracking.
12. Click tracking.
13. Basic widget validation and abuse protection.

## 2.2 Features excluded from this release

Do not implement these features during the Widget target:

- Developer registration and GitHub OAuth.
- Public developer profiles.
- Community project discovery.
- Project comments or reviews.
- Social feeds.
- Bookmarks and follows.
- Billing and subscriptions.
- Advanced analytics dashboards.
- AI-powered features.
- Multiple framework-specific SDKs.
- Automatic GitHub starring.

These features belong to the Community and Studio targets or future iterations.

---

# 3. Technology Stack

## Backend

- Python 3.12+
- Django 5.2
- Django REST Framework
- PostgreSQL
- django-environ
- Requests

## Frontend

- HTML
- CSS
- Vanilla JavaScript
- Django templates where required

## Infrastructure

- Render for initial deployment.
- WhiteNoise for static files.
- Gunicorn for production serving.
- GitHub REST API for repository information.

## Important restrictions

Do not introduce:
- React.
- Vue.
- Redis.
- Celery.
- Microservices.
- Unnecessary frontend build tools.

The widget must be written in framework-independent JavaScript.

---

# 4. System Architecture

Glint will initially use a Django monolithic architecture.

The Widget target requires two Django applications.

## 4.1 Projects app

Responsible for GitHub repository information.

Responsibilities:

- Accept GitHub repository URLs.
- Validate and normalize repository URLs.
- Extract GitHub owner and repository names.
- Retrieve repository metadata.
- Store repository information.
- Cache star counts.
- Refresh repository information when stale.

## 4.2 Widgets app

Responsible for widget functionality.

Responsibilities:

- Create widget configurations.
- Generate public widget identifiers.
- Retrieve public widget configurations.
- Serve widget JavaScript and CSS.
- Record impressions.
- Record button clicks.
- Validate incoming widget requests.

Analytics events should remain within the Widgets app for the initial release.

Do not create a separate analytics app.

## 4.3 Proposed project structure

```text
glint/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── projects/
│   ├── migrations/
│   ├── services/
│   │   └── github.py
│   ├── models.py
│   ├── admin.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   └── tests/
│
├── widgets/
│   ├── migrations/
│   ├── static/
│   │   └── widgets/
│   │       ├── widget.js
│   │       └── widget.css
│   ├── models.py
│   ├── admin.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   └── tests/
│
├── templates/
│
├── static/
│
├── docs/
│   └── widget/
│       └── WIDGET_BUILD_SPEC.md
│
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── manage.py
└── README.md
```

This is the intended structure. The coding agent should not create unnecessary empty modules or duplicate existing Django functionality.

---

# 5. Database Design

## 5.1 Project model

Represents a registered GitHub repository.

Fields:

| Field | Type | Description |
|---|---|---|
| id | UUID or Django primary key | Internal identifier |
| name | CharField | Repository display name |
| slug | SlugField | Unique project slug |
| repository_url | URLField | Canonical GitHub URL |
| github_owner | CharField | Repository owner |
| github_repo | CharField | Repository name |
| description | TextField | Repository description |
| language | CharField | Primary programming language |
| star_count | PositiveIntegerField | Cached star count |
| last_synced_at | DateTimeField | Last successful metadata sync |
| created_at | DateTimeField | Creation timestamp |
| updated_at | DateTimeField | Last update timestamp |

Requirements:

- Only public GitHub repositories are supported.
- Normalize repository URLs before saving.
- Enforce uniqueness on the normalized GitHub owner and repository combination.
- Do not rely on raw URL uniqueness.
- Do not introduce a user ownership relationship until authentication is implemented.

## 5.2 WidgetConfig model

Represents a widget associated with a project.

Fields:

| Field | Type | Description |
|---|---|---|
| id | UUID or Django primary key | Internal identifier |
| project | ForeignKey | Associated project |
| public_id | UUID or secure random identifier | Public widget identifier |
| position | ChoiceField | Inline or floating |
| theme | ChoiceField | Light or dark |
| message | CharField | Widget message |
| button_label | CharField | Action button label |
| show_star_count | BooleanField | Display star count |
| is_active | BooleanField | Widget activation status |
| created_at | DateTimeField | Creation timestamp |
| updated_at | DateTimeField | Last update timestamp |

Requirements:

- Every widget must have a unique public identifier.
- Public identifiers must not expose sequential database IDs.
- Validate all customization fields.
- Inactive widgets must not be served publicly.
- A project may eventually have multiple widget configurations.

## 5.3 WidgetEvent model

Records interactions with a widget.

Fields:

| Field | Type | Description |
|---|---|---|
| id | Django primary key | Internal identifier |
| widget | ForeignKey | Associated widget |
| event_type | ChoiceField | Impression or click |
| origin_domain | CharField | Normalized originating host |
| created_at | DateTimeField | Event timestamp |

Supported events:

- impression
- click

Requirements:

- Validate event types.
- Index widget and timestamp fields.
- Apply rate limiting.
- Avoid collecting unnecessary personal information.
- Do not store full IP addresses by default.
- Treat all incoming events as untrusted.

---

# 6. GitHub Integration

Glint must retrieve public repository metadata using the GitHub REST API.

Example endpoint:

```text
GET https://api.github.com/repos/{owner}/{repo}
```

Relevant response fields:

```json
{
  "name": "example-project",
  "full_name": "developer/example-project",
  "html_url": "https://github.com/developer/example-project",
  "description": "An example project",
  "language": "Python",
  "stargazers_count": 246
}
```

## Requirements

1. Accept only valid GitHub repository URLs.
2. Reject unsupported hosts and malformed URLs.
3. Normalize trailing slashes and `.git` suffixes.
4. Construct the API endpoint from validated owner/repository components.
5. Make requests from the backend, not browser JavaScript.
6. Use finite request timeouts.
7. Handle missing repositories and rate limits.
8. Handle network failures gracefully.
9. Store retrieved metadata in PostgreSQL.
10. Cache star counts.

## Caching

Do not query GitHub every time someone loads a widget.

Use the stored star count and a configurable refresh interval.

The first implementation may use a simple timestamp-based refresh strategy.

Do not introduce Celery or Redis for this.

If a refresh fails, retain the last successful star count and record the failure appropriately.

## Important distinction

A widget click is not equivalent to a completed GitHub star.

Glint can record that a visitor clicked the GitHub button. It cannot claim that the visitor subsequently starred the repository.

---

# 7. Widget Functionality

## 7.1 Inline widget

The inline widget appears inside an element provided by the website owner.

Example:

```html
<div data-glint-widget="PUBLIC_WIDGET_ID"></div>

<script
  src="https://GLINT_HOST/static/widgets/widget.js"
  defer
></script>
```

Requirements:

- Render inside the specified container.
- Respect the container's available width.
- Avoid affecting surrounding layout unnecessarily.
- Support light and dark themes.
- Display the configured message.
- Display the configured button.
- Display the star count when enabled.

## 7.2 Floating widget

The floating widget appears independently of a specific container.

Example:

```html
<script
  src="https://GLINT_HOST/static/widgets/widget.js"
  data-glint-id="PUBLIC_WIDGET_ID"
  data-glint-position="floating"
  defer
></script>
```

Requirements:

- Appear as a floating element.
- Use a fixed position.
- Avoid covering essential website controls.
- Remain responsive on mobile.
- Provide an appropriate stacking order.
- Avoid rendering more than once.

The initial default floating position may be bottom-right.

## 7.3 Themes

Two initial themes:

- Light.
- Dark.

The themes should be implemented using CSS variables.

The widget should not inherit unwanted typography, colors or button styles from the host website.

Use Shadow DOM for CSS isolation where practical.

## 7.4 Widget content

Example:

```text
Enjoying this project?

[ Star on GitHub ★ 246 ]
```

The actual display should use the configured values.

Requirements:

- Project display name.
- Custom message.
- Configurable button label.
- Optional star count.
- Correct GitHub repository destination.

## 7.5 Responsiveness

The widget must work on:

- Desktop.
- Tablet.
- Mobile.

Floating widgets must not obstruct important page controls.

## 7.6 Accessibility

- Use semantic HTML.
- Support keyboard interaction.
- Provide visible focus states.
- Ensure readable contrast.
- Include accessible button labels.
- Respect reduced-motion preferences if animation is introduced.

---

# 8. Widget JavaScript Requirements

The JavaScript embed is a critical part of the product.

It must:

1. Read widget attributes from the script element.
2. Identify inline containers.
3. Identify floating placement.
4. Retrieve the widget configuration.
5. Render the widget.
6. Attach interaction handlers.
7. Record impressions.
8. Record clicks.

## Engineering requirements

- Use an IIFE or another safe encapsulation strategy.
- Avoid polluting the host website's global scope.
- Prevent duplicate initialization.
- Handle missing widget IDs.
- Handle failed API requests.
- Avoid unsafe HTML insertion.
- Use DOM methods and `textContent` for untrusted text.
- Avoid unnecessary dependencies.
- Do not block host-page interaction.
- Do not interfere with the host website's existing styles.

If Glint's API is unavailable, the website must continue working normally.

## Multiple widgets

Design the loader so multiple inline widgets can eventually exist on one page.

Do not let a single script inclusion accidentally initialize the same element repeatedly.

Floating mode must not generate duplicate floating elements.

---

# 9. API Specification

All API endpoints must use the `/api/v1/` prefix.

## 9.1 Health check

```http
GET /api/v1/health/
```

Example response:

```json
{
  "status": "ok"
}
```

Do not expose internal infrastructure or secret values.

## 9.2 Retrieve widget configuration

```http
GET /api/v1/widgets/{public_id}/
```

Example response:

```json
{
  "project": {
    "name": "Example Project",
    "repository_url": "https://github.com/developer/example-project",
    "star_count": 246
  },
  "widget": {
    "position": "inline",
    "theme": "dark",
    "message": "Enjoying this project?",
    "button_label": "Star on GitHub",
    "show_star_count": true
  }
}
```

Requirements:

- Public read-only endpoint.
- Return only active widgets.
- Return 404 for inactive or unknown identifiers.
- Never expose private owner information or credentials.
- Use cached project metadata.

## 9.3 Record widget events

```http
POST /api/v1/widgets/{public_id}/events/
```

Example request:

```json
{
  "event_type": "impression",
  "origin": "https://example.com"
}
```

Allowed event types:

```text
impression
click
```

Example response:

```json
{
  "accepted": true
}
```

Requirements:

- No authentication for this public endpoint.
- Validate the widget identifier.
- Validate event type.
- Validate and normalize origin.
- Apply request throttling.
- Reject oversized or malformed payloads.
- Never accept client-supplied star counts.

---

# 10. Security Requirements

The agent must follow these requirements throughout implementation.

## Backend security

- Keep secrets in environment variables.
- Never commit `.env`.
- Use `DEBUG=False` in production.
- Configure `ALLOWED_HOSTS`.
- Use HTTPS in production.
- Validate all incoming data.
- Use appropriate DRF throttling.
- Do not expose database credentials.
- Do not expose GitHub tokens.
- Do not fetch arbitrary URLs supplied by users.

## Widget security

- Do not inject API responses using unsafe HTML.
- Do not expose private API credentials.
- Use safe external links.
- Use `rel="noopener noreferrer"` when opening external links in a new tab.
- Do not collect unnecessary visitor information.
- Treat origin headers as untrusted input.

## CORS

The widget will run on websites hosted on different domains.

Configure CORS for the required public widget API routes.

Do not enable credentialed cross-origin requests for anonymous widget endpoints.

CORS is not an authentication mechanism.

---

# 11. Implementation Phases

The agent must implement this target in the following order.

Do not skip phases or attempt to implement the entire target in one operation.

## PHASE 1 — Django Foundation

### Objective

Establish the backend foundation required by Glint Widget.

### Tasks

1. Inspect the existing repository.
2. Configure Django.
3. Configure environment variables.
4. Configure PostgreSQL.
5. Install and configure Django REST Framework.
6. Install and configure CORS headers.
7. Configure WhiteNoise.
8. Create the `projects` app.
9. Create the `widgets` app.
10. Configure root URLs.
11. Add a health endpoint.
12. Create initial tests.

### Deliverables

- Working Django application.
- PostgreSQL connection.
- Environment configuration.
- Projects and Widgets apps.
- Health endpoint.
- Initial test structure.

### Acceptance criteria

- `python manage.py check` passes.
- Migrations execute successfully.
- Server starts locally.
- Health endpoint returns success.
- No credentials are committed.

**Stop after completing this phase and report the results.**

## PHASE 2 — GitHub Repository Integration

### Objective

Implement reliable GitHub repository registration and metadata retrieval.

### Tasks

1. Implement GitHub URL validation.
2. Implement URL normalization.
3. Extract owner and repository names.
4. Create the Project model.
5. Implement the GitHub API service.
6. Retrieve repository metadata.
7. Save metadata to PostgreSQL.
8. Implement star-count caching.
9. Implement refresh logic.
10. Handle API failures and rate limits.
11. Register projects through Django admin initially.
12. Write unit and integration tests using mocked HTTP responses.

### Deliverables

- Project model.
- GitHub service.
- Repository validation.
- Metadata synchronization.
- Cached star counts.
- Django admin integration.

### Acceptance criteria

- Valid public GitHub URLs are accepted.
- Invalid URLs are rejected.
- Duplicate repositories cannot be registered.
- Repository metadata is retrieved correctly.
- API errors are handled gracefully.
- GitHub is not called on every widget request.
- Tests do not require a live GitHub connection.

**Stop after completing this phase and report the results.**

## PHASE 3 — Widget Configuration and API

### Objective

Create the widget configuration system and public API.

### Tasks

1. Create WidgetConfig model.
2. Generate unique public identifiers.
3. Implement configuration validation.
4. Register widget configurations through Django admin.
5. Create public configuration serializer.
6. Implement configuration retrieval endpoint.
7. Implement health endpoint if not already completed.
8. Add endpoint tests.

### Deliverables

- WidgetConfig model.
- Public ID generation.
- Widget admin interface.
- Public configuration API.

### Acceptance criteria

- A widget can be associated with a project.
- Every widget has a unique public identifier.
- Active widgets return valid public configuration.
- Inactive widgets return 404.
- API responses expose no private data.
- Invalid configuration values are rejected.

**Stop after completing this phase and report the results.**

## PHASE 4 — JavaScript Widget Engine

### Objective

Build the actual embeddable widget.

### Tasks

1. Create the standalone JavaScript loader.
2. Read embed attributes.
3. Retrieve widget configuration.
4. Implement inline rendering.
5. Implement floating rendering.
6. Implement light theme.
7. Implement dark theme.
8. Implement responsive styling.
9. Implement Shadow DOM isolation.
10. Prevent duplicate initialization.
11. Add accessible interactions.
12. Handle configuration failures gracefully.
13. Create plain HTML test fixtures.

### Deliverables

- `widget.js`
- `widget.css` if required by the implementation.
- Inline widget.
- Floating widget.
- Light and dark themes.
- Installation examples.

### Acceptance criteria

- Inline installation works.
- Floating installation works.
- Both work on plain HTML websites.
- Correct repository links are used.
- The widget is responsive.
- Host-site styles do not unexpectedly affect the widget.
- API failure does not break the host website.
- Duplicate initialization is prevented.

**Stop after completing this phase and report the results.**

## PHASE 5 — Widget Analytics

### Objective

Implement basic widget event collection.

### Tasks

1. Create WidgetEvent model.
2. Implement event serializer.
3. Implement event ingestion endpoint.
4. Track impressions.
5. Track button clicks.
6. Add client-side deduplication.
7. Add server-side throttling.
8. Validate origin values.
9. Add event tests.

### Deliverables

- WidgetEvent model.
- Event endpoint.
- Impression tracking.
- Click tracking.
- Abuse controls.

### Acceptance criteria

- Impressions are recorded.
- Clicks are recorded.
- Invalid event types are rejected.
- Invalid widget IDs are rejected.
- Rate limiting works.
- Duplicate script execution does not create duplicate tracking handlers.
- Clicks are never represented as confirmed GitHub stars.

**Stop after completing this phase and report the results.**

## PHASE 6 — Final Testing and Deployment Preparation

### Objective

Prepare Glint Widget for a controlled public release.

### Tasks

1. Run the complete backend test suite.
2. Test the widget on separate origins.
3. Test mobile responsiveness.
4. Test loading failures.
5. Review API security.
6. Review CORS configuration.
7. Configure production static assets.
8. Prepare Render deployment settings.
9. Update installation documentation.
10. Document known limitations.

### Deliverables

- Tested Widget MVP.
- Deployment configuration.
- Installation guide.
- Updated technical documentation.

### Acceptance criteria

- Backend tests pass.
- Both placements work.
- GitHub metadata is retrieved and cached.
- Public configuration works.
- Analytics work.
- Widget works on an unrelated website.
- No secrets are exposed.
- Production configuration is ready.

**Stop after completing this phase and provide a final implementation report.**

---

# 12. Testing Requirements

Every phase must include tests appropriate to its scope.

Backend tests should cover:

- Model validation.
- Repository URL parsing.
- GitHub API responses.
- Error handling.
- Database constraints.
- API response validation.
- Public identifier lookup.
- Event ingestion.
- Rate limiting.

Widget tests should cover:

- Inline placement.
- Floating placement.
- Themes.
- Responsiveness.
- Duplicate initialization.
- Missing configuration.
- Failed API requests.
- External links.
- Keyboard accessibility.

Do not rely exclusively on manual testing.

Mock external GitHub requests in automated tests.

---

# 13. Documentation Maintenance

The agent must update documentation whenever implementation changes affect:

- API endpoints.
- Database models.
- Environment variables.
- Installation snippets.
- Widget customization options.
- Deployment instructions.
- Security behavior.

Do not allow the documentation to become inconsistent with the implementation.

---

# 14. Agent Working Instructions

These instructions apply to every phase.

1. Read this document completely before implementation.
2. Inspect the existing repository before creating files.
3. Work only on the current phase.
4. Do not implement features belonging to Community or Studio.
5. Do not introduce unapproved dependencies.
6. Do not overwrite existing files without inspecting them.
7. Write tests alongside implementation.
8. Run relevant tests before declaring a phase complete.
9. Update documentation when necessary.
10. Do not proceed to the next phase automatically.

After each phase, report:

### Implementation report

- Objective completed.
- Features implemented.
- Files created.
- Files modified.
- Database changes.
- API changes.
- Tests executed.
- Test results.
- Known limitations.
- Recommended next phase.

Wait for explicit approval before proceeding to the next phase.

---

# 15. Definition of a Successful Widget MVP

The Widget target is complete when a developer can:

1. Register a public GitHub repository.
2. Retrieve its repository information through Glint.
3. Create a widget configuration.
4. Obtain a public widget ID.
5. Copy an installation snippet.
6. Embed the widget on an external website.
7. Display it inline or as a floating element.
8. Customize its message and appearance.
9. Display the cached GitHub star count.
10. Record widget impressions and clicks.

The result must be reliable, lightweight, secure, and usable without requiring the website owner to adopt a particular frontend framework.

**This is the complete scope of Glint Widget v1. Do not expand it into the Community or Studio products during this implementation.**