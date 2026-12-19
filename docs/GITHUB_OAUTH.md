# GitHub OAuth setup

Create a GitHub OAuth App and configure:

- Homepage URL: the Glint public base URL.
- Authorization callback URL: the exact `GITHUB_OAUTH_REDIRECT_URI`.

Set environment variables:

```text
GITHUB_OAUTH_CLIENT_ID=...
GITHUB_OAUTH_CLIENT_SECRET=...
GITHUB_OAUTH_REDIRECT_URI=http://localhost:8000/accounts/github/callback/
```

Production callback URLs must use HTTPS and match the GitHub OAuth App exactly.
Set `SITE_URL` to Glint's public HTTPS base URL in production so verification
and password-reset links do not point to a local development server. Configure
these values in the deployment's secret/environment settings as well as local
`.env` during development.

Glint requests `read:user user:email` only. Repository write permissions and private repository access are not requested.

Email delivery:

```text
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
```

For SMTP:

```text
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=...
EMAIL_HOST_PASSWORD=...
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=noreply@example.com
```
