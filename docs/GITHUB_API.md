# GitHub repository metadata

Glint uses `GITHUB_TOKEN` only on the server when reading public repository
metadata. Configure it in the local `.env` file and in the deployment's
environment or secret manager. Never expose it to browser code.

Use a fine-grained personal access token limited to public repositories with
read-only repository metadata permission. No repository write permission is
needed.

`GITHUB_REPOSITORY_CACHE_TTL` controls the metadata and star-count cache in
seconds; it defaults to 300. `GITHUB_REFRESH_INTERVAL_MINUTES` controls how
often a project's stored metadata is synchronized, except when an explicit
refresh is requested.
