import re
from urllib.parse import urlparse


OWNER_REPO_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}[A-Za-z0-9])?$")
REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


def parse_github_repository_url(url):
    if not isinstance(url, str):
        raise ValueError("Repository URL must be a string.")

    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or parsed.query or parsed.fragment:
        raise ValueError("Enter a valid public GitHub repository URL.")
    if parsed.hostname not in {"github.com", "www.github.com"}:
        raise ValueError("Repository URL must use github.com.")

    path_parts = [part for part in parsed.path.split("/") if part]
    if len(path_parts) != 2:
        raise ValueError("Repository URL must contain an owner and repository.")

    owner, repository = path_parts
    if repository.endswith(".git"):
        repository = repository[:-4]

    if (
        not OWNER_REPO_PATTERN.fullmatch(owner)
        or not REPOSITORY_PATTERN.fullmatch(repository)
        or not repository
    ):
        raise ValueError("Invalid GitHub owner or repository.")

    return owner, repository


def normalize_github_repository_url(url):
    owner, repository = parse_github_repository_url(url)
    return f"https://github.com/{owner.lower()}/{repository.lower()}"
