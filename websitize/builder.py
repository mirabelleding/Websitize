import json
import tempfile
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup

from websitize.config import Config, resolve_project
from websitize.document import (
    navigation,
    parse_document,
    relative_url,
    rewrite_links,
)

MARKER = ".websitize"


def discover(root: Path, config: Config, output: Path) -> list[str]:
    entry = (root / config.source.entry).resolve()

    if (
        not entry.is_relative_to(root)
        or not entry.is_file()
        or entry.suffix.lower() != ".md"
        or ".git" in entry.relative_to(root).parts
    ):
        raise ValueError(f"Invalid entry document: {config.source.entry}")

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
        and ".git" not in path.relative_to(root).parts
    }
    home = entry.relative_to(root).as_posix()
    sources.discard(home)
    ordered = [home]

    for source in config.source.order:
        if source in sources:
            ordered.append(source)
            sources.remove(source)

    return ordered + sorted(sources, key=lambda x: (x.casefold(), x))


def build(
    root: Path,
    config: Config | None = None,
    *,
    css: Path | None = None,
) -> list[str]:
    root = root.resolve()
    config = config if config is not None else Config()
    output = (root / config.output).resolve()

    if output == root or not output.is_relative_to(root):
        raise ValueError("Output must be a dedicated directory within root")

    if ".git" in output.relative_to(root).parts:
        raise ValueError("Output cannot be inside .git")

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
        raise ValueError(f"Refusing to replace unowned output: {output}")

    sources = discover(root, config, output)
    project = resolve_project(root, config.project)
    entry = sources[0]
    documents = {
        source: parse_document(
            root, source, entry,
            config.source.trusted_html,
        )
        for source in sources
    }
    destinations = [doc.output for doc in documents.values()]

    if len(destinations) != len(set(destinations)):
        raise ValueError("Multiple documents resolve to the same page")

    resources = files("websitize").joinpath("resources")
    env = Environment(
        loader=PackageLoader("websitize", "resources"),
        autoescape=True,
        undefined=StrictUndefined,
    )
    env.filters["anchor"] = quote
    template = env.get_template("template.html.j2")
    warnings = []
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "site"
        staging.mkdir()

        for document in documents.values():
            warnings.extend(
                rewrite_links(
                    document,
                    documents,
                    root, staging,
                    project,
                )
            )
            destination = staging / document.output
            destination.parent.mkdir(parents=True, exist_ok=True)
            page = template.render(
                title=document.title,
                project=project.title or root.name,
                namespace=project.namespace,
                repository=project.repository or "",
                home=relative_url(document.output, "index.html"),
                css=relative_url(document.output, "style.css"),
                theme=relative_url(document.output, "theme.css"),
                js=relative_url(document.output, "navigation.js"),
                source=(
                    f"{project.repository}/blob/"
                    f"{quote(project.revision or 'HEAD', safe='')}/"
                    f"{quote(document.source)}"
                    if project.repository
                    else ""
                ),
                search=relative_url(document.output, "search.json"),
                navigation=navigation(document, documents, entry),
                content=Markup(str(document.body)),
            )
            destination.write_text(page, encoding="utf-8")

        for name in ("style.css", "navigation.js"):
            (staging / name).write_bytes(
                resources.joinpath(name).read_bytes()
            )

        stylesheet = (
            resources
            .joinpath("themes", f"{config.theme}.css")
            .read_text(encoding="utf-8")
        )

        if css is not None:
            stylesheet += (
                "\n" + (root / css).read_text(encoding="utf-8")
            )

        (staging / "theme.css").write_text(
            stylesheet,
            encoding="utf-8",
        )
        index = [
            {
                "title": document.title,
                "url": quote(document.output),
                "text": " ".join(document.body.stripped_strings),
            }
            for document in documents.values()
        ]
        (staging / "search.json").write_text(
            json.dumps(index, ensure_ascii=False),
            encoding="utf-8",
        )
        (staging / ".nojekyll").touch()
        (staging / MARKER).write_text("Websitize\n", encoding="utf-8")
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
