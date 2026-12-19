# Deploy Glint on Render with Neon

## Render web service

The root `render.yaml` defines a free Render web service. It does not create a
database; Glint uses the external Neon Postgres database.

The Blueprint uses the repository's existing build and start commands and
health check:

- Build: `bash build.sh` (installs dependencies, collects static assets, and runs
  migrations)
- Start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
- Health check: `/api/v1/health/`

When creating the Blueprint, provide the `DATABASE_URL` prompted for by
Render using the Neon connection string, with SSL enabled (`sslmode=require`).
Keep the database URL private. Render free web services can sleep when idle;
the database remains managed separately by Neon.

## Required production configuration

The Blueprint generates `SECRET_KEY` and sets `DEBUG=False`. It prompts for:

- `DATABASE_URL`: Neon Postgres connection string.
- `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
  `R2_BUCKET_NAME`, and `R2_PUBLIC_URL`: Cloudflare R2 media storage for
  Community avatars and project cover images.
- `DEFAULT_FROM_EMAIL` and `BREVO_API_KEY` for verified Brevo transactional
  email.
- `GITHUB_OAUTH_CLIENT_ID` and `GITHUB_OAUTH_CLIENT_SECRET` for GitHub sign-in.
- `GITHUB_TOKEN` for authenticated public repository metadata lookups.

Glint recognizes Render's `RENDER_EXTERNAL_HOSTNAME` to allow the service host,
build its HTTPS `SITE_URL`, derive the GitHub OAuth callback, and trust the
service origin for CSRF. Set `SITE_URL`, `ALLOWED_HOSTS`, and
`CSRF_TRUSTED_ORIGINS` explicitly if using a custom domain. Configure the
GitHub OAuth App callback to exactly match
`https://<public-host>/accounts/github/callback/`.

The public widget API and widget static assets allow cross-origin requests from
any website, without cookies or credentials. No per-site CORS environment
variable is needed. This is scoped to `/api/v1/` and `/static/widgets/`; it does
not enable cross-origin access to Studio or other pages. The widget
configuration is public by design, and CORS is not an authorization mechanism.

### Cloudflare R2 media

Create an R2 bucket and a bucket-scoped API token with object read/write access.
Configure a public HTTPS custom domain for the bucket so profile avatars and
project cover images can be displayed without authentication. Set
`R2_PUBLIC_URL` to that HTTPS origin only (for example,
`https://media.example.com`), with no path or trailing object name. The app
stores media under the `glint-community/` prefix.

Set all five R2 variables in Render before deploying. Production settings fail
closed when any are missing; local development continues to use `MEDIA_ROOT`
and does not require R2. Never commit or share the R2 access key or secret.
Uploaded images are limited to JPEG, PNG, or WebP, 5 MB, and 25 megapixels.
Static files continue to be served by WhiteNoise; R2 is only for user-uploaded
media.

The build command runs `collectstatic` and `migrate` before starting Gunicorn.
The Community migration creates private profiles for existing accounts.

## Create the initial administrator

Free Render web services do not provide Shell or SSH access. After the first
successful deploy and migrations, run the command from a trusted local
checkout, connecting it to the same Neon database. In PowerShell, set the
variables only for the current session:

```powershell
$env:DEBUG = "False"
$env:SECRET_KEY = "<temporary-local-settings-key>"
$env:DATABASE_URL = "<Neon connection string>"
$env:DJANGO_SUPERUSER_EMAIL = "<admin email>"
$env:DJANGO_SUPERUSER_PASSWORD = "<strong unique password>"
# Optional; defaults to the email address.
$env:DJANGO_SUPERUSER_USERNAME = "<admin username>"
& .\.virtualenv\Scripts\python.exe manage.py seed_superuser
```

Use a local Python environment with the project requirements installed. The
temporary settings key is only needed to load production settings for this
one-off command; it does not change the key configured in Render. Remove the
temporary environment variables after the command completes. The command
validates the configured password policy, is idempotent, does not change an
existing superuser's password, and refuses to promote a regular account.
