from importlib.resources import files
from pathlib import Path

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
)

from websitize.repository import (
    DIRECTORY_LINK,
    FILE_LINK,
    git,
    repository_url,
    validate_link_template,
)


def available_themes() -> tuple[str, ...]:
    styles = (
        files("websitize")
        .joinpath("resources", "themes")
    )

    return tuple(
        sorted(
            file.name.removesuffix(".css")
            for file in styles.iterdir()
            if file.is_file()
            and file.name.endswith(".css")
        )
    )


class Settings(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        validate_assignment=True,
    )


class RepositoryLinks(Settings):
    file: str = FILE_LINK
    directory: str = DIRECTORY_LINK

    @field_validator("file", "directory")
    @classmethod
    def validate_template(cls, value: str) -> str:
        return validate_link_template(value)


class Project(Settings):
    title: str | None = None
    namespace: str = ""
    namespace_url: HttpUrl | None = None
    repository: str | None = "auto"
    revision: str | None = None
    links: RepositoryLinks = Field(default_factory=RepositoryLinks)
    repository_icon: str | None = "github"

    @field_validator("repository")
    @classmethod
    def validate_repository(cls, value: str | None) -> str | None:
        if (
            value not in (None, "auto")
            and not repository_url(value)
        ):
            raise ValueError(
                "Expected an HTTP(S) or SSH repository URL or auto"
            )

        return value


class DocumentGroup(Settings):
    group: str = Field(min_length=1)
    documents: list[str] = Field(min_length=1)


class Source(Settings):
    entry: str = "README.md"
    include: list[str] = Field(
        default_factory=lambda: ["docs/**/*.md"],
    )
    order: list[str | DocumentGroup] = Field(default_factory=list)
    trusted_html: bool = False


class Embedding(Settings):
    restrict_navigation: bool = False
    zoom: bool = False


class Config(Settings):
    project: Project = Field(default_factory=Project)
    source: Source = Field(default_factory=Source)
    output: str = "build/website"
    theme: str = Field(
        default="default",
        validate_default=True,
    )
    attribution: bool = True
    embedding: Embedding = Field(default_factory=Embedding)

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


def resolve_project(root: Path, project: Project) -> Project:
    repository = project.repository

    if repository == "auto":
        repository = git(
            root,
            "remote",
            "get-url",
            "origin",
        )

    repository = (
        repository_url(repository)
        if repository
        else None
    )

    title = project.title or (
        repository.rsplit("/", 1)[-1]
        if repository
        else root.name
    )
    revision = (
        project.revision
        or git(root, "rev-parse", "HEAD")
    )

    return (
        project
        .model_copy(
            update={
                "title": title,
                "repository": repository,
                "revision": revision or "HEAD",
            }
        )
    )


def load_config(path: Path | None = None) -> Config:
    if path is None:
        return Config()

    data = yaml.safe_load(
        path
        .read_text(encoding="utf-8")
    )

    return (
        Config
        .model_validate(
            {}
            if data is None
            else data
        )
    )
