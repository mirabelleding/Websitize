import re
import subprocess
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

FILE_LINK = "{repository}/blob/{revision}/{path}"
DIRECTORY_LINK = "{repository}/tree/{revision}/{path}"


def repository_url(value: str) -> str | None:
    if not value or re.search(r"[\s\\\x00-\x1f\x7f]", value):
        return None

    if "://" not in value:
        remote = re.fullmatch(
            r"(?:(?:[^@:/]+@)([^:/]+)|([^:/]+\.[^:/]+)):(.+)",
            value,
        )

        if not remote:
            return None

        named_host, bare_host, path = remote.groups()
        host = named_host or bare_host
        value = f"ssh://{host}/{path.lstrip('/')}"

    try:
        url = urlsplit(value)
        host = url.hostname
        port = url.port
        path = url.path.strip("/")

        if (
            url.scheme not in ("http", "https", "ssh")
            or not host
            or not path
            or url.query
            or url.fragment
            or "?" in value
            or "#" in value
            or re.search(r"%(?![\da-fA-F]{2})", path)
        ):
            return None

        parts = [
            unquote(part, errors="strict") for part in path.split("/")
        ]
        parts[-1] = parts[-1].removesuffix(".git")

        if any(
            part in ("", ".", "..")
            or re.search(r"[/\\\x00-\x1f\x7f]", part)
            for part in parts
        ):
            return None

    except ValueError:
        return None

    if ":" in host:
        host = f"[{host}]"

    elif not re.fullmatch(r"[\w.-]+", host):
        return None

    scheme = (
        "https"
        if url.scheme == "ssh"
        else url.scheme
    )

    # An SSH port does not identify the repository's HTTP(S) port.
    if port is not None and url.scheme != "ssh":
        host = f"{host}:{port}"

    return f"{scheme}://{host}/" + "/".join(
        quote(part) for part in parts
    )


def validate_link_template(template: str) -> str:
    remainder = re.sub(
        r"\{(?:repository|revision|path)\}",
        "",
        template,
    )

    if (
        not template.startswith((
            "{repository}/", "{repository}?", "{repository}#",
        ))
        or "{path}" not in template
        or re.search(r"[{}\s\\\x00-\x1f\x7f]", remainder)
    ):
        raise ValueError(
            "Invalid repository link template: use {repository}, "
            "{revision} and {path}; start with {repository} and include {path}"
        )

    return template


def source_url(
    repository: str,
    revision: str,
    path: str,
    template: str = FILE_LINK,
) -> str:
    return template.format(
        repository=repository,
        revision=quote(revision, safe=""),
        path=quote(path),
    )


def git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            check=True,
        )

    except (OSError, subprocess.CalledProcessError):
        return None

    return result.stdout.strip() or None
