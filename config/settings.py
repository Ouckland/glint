"""
Django settings for Glint Widget.
"""

from pathlib import Path
from urllib.parse import urlsplit

import environ
from django.core.exceptions import ImproperlyConfigured

from config.static_headers import add_widget_cors_headers


BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
)
env.read_env(BASE_DIR / ".env")

RENDER_EXTERNAL_HOSTNAME = env("RENDER_EXTERNAL_HOSTNAME", default="").strip()
DEBUG = env.bool("DEBUG", default=not bool(RENDER_EXTERNAL_HOSTNAME))
if DEBUG:
    SECRET_KEY = env("SECRET_KEY", default="django-insecure-development-only")
else:
    SECRET_KEY = env("SECRET_KEY")
default_allowed_hosts = ["localhost", "127.0.0.1", "[::1]"]
if RENDER_EXTERNAL_HOSTNAME:
    default_allowed_hosts.append(RENDER_EXTERNAL_HOSTNAME)
ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS",
    default=default_allowed_hosts,
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "storages",
    "projects",
    "widgets",
    "accounts",
    "community",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "community.context_processors.community_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

if DEBUG:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": env.db("DATABASE_URL"),
    }
    DATABASES["default"]["CONN_MAX_AGE"] = 600

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTHENTICATION_BACKENDS = [
    "accounts.backends.EmailBackend",
]

EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@glint.local")
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend",
)
BREVO_API_KEY = env("BREVO_API_KEY", default="")
BREVO_SENDER_NAME = env("BREVO_SENDER_NAME", default="Glint")
BREVO_REQUEST_TIMEOUT = env.float("BREVO_REQUEST_TIMEOUT", default=10)
SITE_URL = env(
    "SITE_URL",
    default=(
        f"https://{RENDER_EXTERNAL_HOSTNAME}"
        if RENDER_EXTERNAL_HOSTNAME
        else ""
    ),
)

GITHUB_OAUTH_CLIENT_ID = env("GITHUB_OAUTH_CLIENT_ID", default="")
GITHUB_OAUTH_CLIENT_SECRET = env("GITHUB_OAUTH_CLIENT_SECRET", default="")
GITHUB_OAUTH_REDIRECT_URI = env(
    "GITHUB_OAUTH_REDIRECT_URI",
    default=(
        f"{SITE_URL.rstrip('/')}/accounts/github/callback/"
        if SITE_URL
        else ""
    ),
)

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
if not DEBUG:
    r2_account_id = env("R2_ACCOUNT_ID", default="").strip()
    r2_access_key_id = env("R2_ACCESS_KEY_ID", default="").strip()
    r2_secret_access_key = env("R2_SECRET_ACCESS_KEY", default="").strip()
    r2_bucket_name = env("R2_BUCKET_NAME", default="").strip()
    r2_public_url = env("R2_PUBLIC_URL", default="").strip().rstrip("/")
    missing_r2_settings = [
        name
        for name, value in (
            ("R2_ACCOUNT_ID", r2_account_id),
            ("R2_ACCESS_KEY_ID", r2_access_key_id),
            ("R2_SECRET_ACCESS_KEY", r2_secret_access_key),
            ("R2_BUCKET_NAME", r2_bucket_name),
            ("R2_PUBLIC_URL", r2_public_url),
        )
        if not value
    ]
    if missing_r2_settings:
        raise ImproperlyConfigured(
            "Production media storage requires: "
            + ", ".join(missing_r2_settings)
        )
    r2_public_parts = urlsplit(r2_public_url)
    if (
        r2_public_parts.scheme != "https"
        or not r2_public_parts.netloc
        or r2_public_parts.username
        or r2_public_parts.password
        or r2_public_parts.path not in ("", "/")
        or r2_public_parts.query
        or r2_public_parts.fragment
    ):
        raise ImproperlyConfigured(
            "R2_PUBLIC_URL must be an HTTPS origin without a path, query, or fragment."
        )
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "access_key": r2_access_key_id,
            "secret_key": r2_secret_access_key,
            "bucket_name": r2_bucket_name,
            "endpoint_url": (
                f"https://{r2_account_id}.r2.cloudflarestorage.com"
            ),
            "region_name": "auto",
            "addressing_style": "path",
            "custom_domain": r2_public_parts.netloc,
            "url_protocol": "https:",
            "querystring_auth": False,
            "file_overwrite": False,
            "location": "glint-community",
            "object_parameters": {
                "CacheControl": "public, max-age=31536000"
            },
        },
    }
    MEDIA_URL = f"{r2_public_url}/glint-community/"
WHITENOISE_ADD_HEADERS_FUNCTION = add_widget_cors_headers

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("DRF_ANON_THROTTLE_RATE", default="100/hour"),
        "widget_events": env("WIDGET_EVENT_THROTTLE_RATE", default="60/hour"),
    },
}

CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = False
CORS_URLS_REGEX = r"^/(api/v1|static/widgets)/"

SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=not DEBUG)
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=not DEBUG)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=not DEBUG)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
default_csrf_trusted_origins = (
    [f"https://{RENDER_EXTERNAL_HOSTNAME}"]
    if RENDER_EXTERNAL_HOSTNAME
    else []
)
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=default_csrf_trusted_origins,
)
SECURE_HSTS_SECONDS = env.int(
    "SECURE_HSTS_SECONDS",
    default=31536000 if not DEBUG else 0,
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS",
    default=False,
)
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)

GITHUB_API_TIMEOUT = env.float("GITHUB_API_TIMEOUT", default=10.0)
GITHUB_REFRESH_INTERVAL_MINUTES = env.int(
    "GITHUB_REFRESH_INTERVAL_MINUTES",
    default=60,
)
GITHUB_TOKEN = env("GITHUB_TOKEN", default="")
GITHUB_REPOSITORY_CACHE_TTL = env.int(
    "GITHUB_REPOSITORY_CACHE_TTL",
    default=300,
)

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "studio_app"
LOGOUT_REDIRECT_URL = "home"
