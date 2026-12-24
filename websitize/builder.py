import json
import shutil
import tempfile
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup

from websitize.config import Config, Project, resolve_project
from websitize.page import (
    parse_page,
    relative_url,
    rewrite_links,
)
from websitize.repository import source_url
from websitize.sidebar import index_page, navigation

MARKER = ".websitize"


def discover(
    root: Path,
    config: Config,
    output: Path,
) -> list[str]:
    entry = (
        root
        / config.source.entry
    ).resolve()

    if (
        not entry.is_relative_to(root)
        or not entry.is_file()
        or entry.suffix.lower() != ".md"
    ):
        raise ValueError(
            f"Invalid entry document: {config.source.entry}"
        )

    if entry.is_relative_to(output):
        raise ValueError("Entry document cannot be inside output")

    sources = {
        path.relative_to(root).as_posix()
        for pattern in config.source.include
        for path in root.glob(pattern)
        if path.is_file()
        and path.suffix.lower() == ".md"
        and path.resolve().is_relative_to(root)
        and not path.resolve().is_relative_to(output)
    }
    home = entry.relative_to(root).as_posix()
    sources.discard(home)
    ordered = [home]

    for item in config.source.order:
        documents = (
            [item] if isinstance(item, str)
            else item.documents
        )

        for source in documents:
            if source in sources:
                ordered.append(source)
                sources.remove(source)

    return (
        ordered
        + sorted(
            sources,
            key=lambda x: (x.casefold(), x)
        )
    )


def prepare_repository_icon(
    root: Path,
    staging: Path,
    output: Path,
    project: Project,
) -> str | None:
    icon = project.repository_icon

    if not project.repository:
        return None

    if icon in (None, "github"):
        return icon

    path = (root / icon).resolve()

    if (
        Path(icon).is_absolute()
        or not path.is_relative_to(root)
        or path.is_relative_to(output)
        or ".git" in path.relative_to(root).parts
        or not path.is_file()
        or path.suffix.lower() not in {
            ".svg", ".png", ".jpg", ".jpeg",
            ".webp", ".gif", ".ico",
        }
    ):
        raise ValueError(f"Invalid repository icon: {icon}")

    asset = f"_assets/{path.relative_to(root).as_posix()}"

    destination = staging / asset
    destination.parent.mkdir(
        parents=True, exist_ok=True
    )
    shutil.copyfile(path, destination)

    return asset


def build(
    root: Path,
    config: Config | None = None,
    *,
    css: Path | None = None,
) -> list[str]:
    root = root.resolve()
    config = (
        config
        if config is not None
        else Config()
    )
    output = (root / config.output).resolve()

    if output == root or not output.is_relative_to(root):
        raise ValueError(
            "Output must be a dedicated directory within root"
        )

    if any(
        part.casefold() == ".git"
        for part in output.parts
    ):
        raise ValueError(
            "One might reconsider that destination.☕️"
        )

    if output.exists() and (
        not output.is_dir()
        or (
            any(output.iterdir())
            and (
                not (output / MARKER).is_file()
                or (output / MARKER).read_text() != "Websitize\n"
            )
        )
    ):
        raise ValueError(
            f"Refusing to replace unowned output: {output}"
        )

    sources = discover(
        root, config, output
    )
    project = resolve_project(
        root, config.project
    )
    entry = sources[0]
    pages = {
        source: parse_page(
            root, source, entry,
            config.source.trusted_html,
        )
        for source in sources
    }
    destinations = [
        page.output for page
        in pages.values()
    ]

    if len(destinations) != len(set(destinations)):
        raise ValueError(
            "Multiple documents resolve to the same page"
        )

    resources = files("websitize").joinpath("resources")

    env = Environment(
        loader=PackageLoader(
            "websitize", "resources"
        ),
        autoescape=True,
        undefined=StrictUndefined,
    )

    env.filters["anchor"] = quote
    template = env.get_template("template.html.j2")
    warnings = []
    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with tempfile.TemporaryDirectory(
        dir=output.parent
    ) as temporary:
        staging = Path(temporary) / "site"
        staging.mkdir()

        icon = prepare_repository_icon(
            root, staging,
            output, project,
        )

        for page in pages.values():
            warnings.extend(
                rewrite_links(
                    page, pages, root,
                    staging, project,
                )
            )
            destination = staging / page.output
            destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            html = template.render(
                title=page.title,
                project=project.title or root.name,
                namespace=project.namespace,
                attribution=config.attribution,
                embedding=config.embedding,
                repository=project.repository or "",
                namespace_url=project.namespace_url,
                repository_icon=(
                    relative_url(page.output, icon)
                    if icon not in (None, "github")
                    else icon
                ),
                home=relative_url(
                    page.output, "index.html",
                ),
                css=relative_url(
                    page.output, "style.css"
                ),
                theme=relative_url(
                    page.output, "theme.css"
                ),
                js=relative_url(
                    page.output, "navigation.js"
                ),
                source=(
                    source_url(
                        project.repository,
                        project.revision or "HEAD",
                        page.source,
                        project.links.file,
                    )
                    if project.repository
                    else ""
                ),
                search=relative_url(
                    page.output, "search.json"
                ),
                navigation=navigation(
                    page, pages, entry,
                    config.source.order,
                ),
                content=Markup(
                    str(page.body)
                ),
            )
            destination.write_text(
                html, encoding="utf-8"
            )

        for name in (
            "style.css", "navigation.js"
        ):
            (staging / name).write_bytes(
                resources
                .joinpath(name)
                .read_bytes()
            )

        stylesheet = (
            resources
            .joinpath(
                "themes",
                f"{config.theme}.css",
            )
            .read_text(encoding="utf-8")
        )

        if css is not None:
            stylesheet += (
                "\n" + (root / css).read_text(
                    encoding="utf-8"
                )
            )

        (
            (staging / "theme.css")
            .write_text(
                stylesheet,
                encoding="utf-8",
            )
        )

        index = [
            index_page(page)
            for page in pages.values()
        ]

        (
            (staging / "search.json")
            .write_text(
                json.dumps(
                    index, ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        )

        (staging / ".nojekyll").touch()
        (
            (staging / MARKER)
            .write_text(
                "Websitize\n",
                encoding="utf-8",
            )
        )

        backup = Path(temporary) / "previous"

        if output.exists():
            output.rename(backup)

        try:
            staging.rename(output)

        except OSError:
            if backup.exists():
                backup.rename(output)

            raise

    return warnings
