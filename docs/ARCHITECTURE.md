# Glint Architecture

Glint is a Django monolith. Widget, Studio, and Community share the same
database and project records; they do not run as separate services.

## Runtime

- Django 5.2 and Django REST Framework
- PostgreSQL in production; SQLite for local development
- Django templates, vanilla JavaScript, and CSS
- WhiteNoise for static assets
- Cloudflare R2 for production Community images; local filesystem in development
- Render and Gunicorn

## Applications

### `projects`

Owns projects, optional GitHub repository metadata, GitHub URL normalization,
and synchronization. A project can exist without GitHub; that is required for
Community-only projects. Widget creation still requires a GitHub repository.

### `widgets`

Owns widget configurations, the public configuration and event APIs, embeddable
static assets, and widget analytics. Public APIs expose only widget display
configuration and public repository details.

### `accounts`

Owns account flows and the authenticated Studio workspace. Studio views scope
project and widget operations to the signed-in owner.

### `community`

Owns public developer profiles, shared technology/category records, and
Community project publications. A profile starts private. Publishing is
explicit, only an account owner can manage their publication, and a public
developer profile is required before publication. Ownerless legacy projects
are not claimable or publishable through Community.

Community publications reference the existing `projects.Project`; they do not
duplicate it. Community-curated descriptions, images, categories, and
technologies live on the publication record so GitHub synchronization cannot
overwrite those fields.

Public discovery filters exclusively to published projects owned by developers
with public profiles. Search and taxonomy/status filters are served from the
database, and project lists are paginated. Likes are public counts; bookmarks
are private to the signed-in user. Unique constraints enforce one like and one
bookmark per user and project. A developer cannot like their own project.

## Data boundaries

- Projects and widgets remain usable without Community publication.
- Projects without a GitHub repository cannot have a Widget.
- Publication visibility is distinct from the private Studio project record.
- Only published projects belonging to public profiles are returned by public
  Community views.
- Bookmark lists are authenticated and never expose another user's saved items.
- A draft preview is owner-only; unpublishing does not delete the Studio
  project or its widgets.
- The public Widget API and Community pages do not expose private Studio
  settings or analytics.

## Media storage

Community profile avatars and project cover images use Django's default storage.
Local development uses `MEDIA_ROOT`; production uses a public HTTPS R2 domain.
R2 credentials are used by the server only and must not be exposed in templates
or client-side code. Production requires the R2 environment variables described
in [Render deployment](RENDER_DEPLOYMENT.md).

## Public and private surfaces

Public:

- Marketing pages and Community developer/project pages
- Widget configuration and event APIs
- Widget static assets and health endpoint

Authenticated:

- Studio project, Widget, and analytics pages
- Developer profile editing and publication management
- Draft previews

Private:

- Django admin
- Project/widget ownership data and account settings
