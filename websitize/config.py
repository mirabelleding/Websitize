import re
import subprocess
from importlib.resources import files
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator


def available_themes() -> tuple[str, ...]:
    styles = files("websitize").joinpath("resources", "themes")

    return tuple(sorted(
        file.name.removesuffix(".css")
        for file in styles.iterdir()
        if file.is_file() and file.name.endswith(".css")
    ))


class Settings(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        validate_assignment=True,
    )


class Project(Settings):
    title: str | None = None
    namespace: str = ""
    repository: str | None = "auto"
    revision: str | None = None

    @field_validator("repository")
    @classmethod
    def validate_repository(cls, value: str | None) -> str | None:
        if value not in (None, "auto") and not github_url(value):
            raise ValueError("Expected a GitHub repository URL or auto")

        return value


class Source(Settings):
    entry: str = "README.md"
    include: list[str] = Field(
        default_factory=lambda: ["docs/**/*.md"],
    )
    order: list[str] = Field(default_factory=list)
    trusted_html: bool = False


class Config(Settings):
    project: Project = Field(default_factory=Project)
    source: Source = Field(default_factory=Source)
    output: str = "build/website"
    theme: str = Field(default="default", validate_default=True)

    @field_validator("theme")
    @classmethod
    def validate_theme(cls, value: str) -> str:
        themes = available_themes()

        if value not in themes:
            raise ValueError(
                f"Unknown theme: {value}. "
                f"Available themes: {', '.join(themes)}."
            )

        return value


def github_url(value: str) -> str | None:
    value = re.sub(r"^git@github\.com:", "https://github.com/", value)
    value = re.sub(
        r"^ssh://git@github\.com/", "https://github.com/", value,
    )
    url = urlsplit(value)
    path = url.path.strip("/").removesuffix(".git")

    if (
        url.scheme not in ("http", "https")
        or url.netloc != "github.com"
        or not re.fullmatch(r"[\w.-]+/[\w.-]+", path)
    ):
        return None

    return f"https://github.com/{path}"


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


def resolve_project(root: Path, project: Project) -> Project:
    repository = project.repository

    if repository == "auto":
        repository = git(root, "remote", "get-url", "origin")

    repository = github_url(repository) if repository else None
    title = project.title or (
        repository.rsplit("/", 1)[-1] if repository else root.name
    )
    revision = project.revision or git(root, "rev-parse", "HEAD")

    return Project(
        title=title,
        namespace=project.namespace,
        repository=repository,
        revision=revision or "HEAD",
    )


def load_config(path: Path | None = None) -> Config:
    if path is None:
        return Config()

    data = yaml.safe_load(path.read_text(encoding="utf-8"))

    return Config.model_validate({} if data is None else data)
