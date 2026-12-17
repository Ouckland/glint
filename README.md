# Glint Widget

Glint Widget is the Django backend foundation for an embeddable project-support widget.

## Local setup

Python 3.12+ and PostgreSQL are required.

1. Create and activate a virtual environment.
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and update the values.
4. Create a PostgreSQL database matching `DATABASE_URL`.
5. Run migrations: `python manage.py migrate`
6. Start the server: `python manage.py runserver`

The health endpoint is available at `GET /api/v1/health/`.

## Environment

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Django secret key; keep private outside development |
| `DEBUG` | Django debug mode |
| `ALLOWED_HOSTS` | Comma-separated Django hosts |
| `DATABASE_URL` | PostgreSQL connection URL |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed browser origins |
| `SECURE_SSL_REDIRECT` | Redirect HTTP requests to HTTPS |
| `DRF_ANON_THROTTLE_RATE` | Anonymous DRF throttle rate |

The `.env` file must not be committed.

## Tests

The foundation test settings use an isolated in-memory SQLite database:

```text
python manage.py check
python manage.py test --settings=config.test_settings
```
