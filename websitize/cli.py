import json
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
from importlib.resources import files
from pathlib import Path
from typing import Annotated

import typer
import yaml

from websitize.builder import build as generate
from websitize.config import Config, available_themes, load_config

app = typer.Typer(no_args_is_help=True, chain=True)


def settings(
    config: Path | None,
    output: str | None,
    theme: str | None,
) -> Config:
    try:
        resolved = load_config(config)

        if output is not None:
            resolved.output = output

        if theme is not None:
            resolved.theme = theme

    except (OSError, ValueError, yaml.YAMLError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error

    return resolved


def run_build(
    root: Path,
    config: Config,
    css: Path | None = None,
) -> None:
    try:
        warnings = generate(root, config, css=css)

    except (OSError, ValueError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error

    for warning in warnings:
        typer.echo(f"Warning: {warning}", err=True)

    typer.echo(f"Website generated: {root / config.output}")


@app.command()
def build(
    root: Annotated[
        Path, typer.Option(help="Project source directory.")
    ] = Path("."),
    config: Annotated[
        Path | None, typer.Option(help="YAML configuration file.")
    ] = None,
    output: Annotated[
        str | None, typer.Option(help="Website output directory.")
    ] = None,
    theme: Annotated[
        str | None,
        typer.Option(help="Built-in theme. Run websitize themes to list.")
    ] = None,
    css: Annotated[
        Path | None,
        typer.Option(help="Custom CSS layered over the selected theme.")
    ] = None,
) -> None:
    """Generate a static website."""
    run_build(root, settings(config, output, theme), css)


@app.command()
def serve(
    root: Annotated[
        Path, typer.Option(help="Project source directory.")
    ] = Path("."),
    config: Annotated[
        Path | None, typer.Option(help="YAML configuration file.")
    ] = None,
    output: Annotated[
        str | None, typer.Option(help="Generated website directory.")
    ] = None,
    port: Annotated[
        int, typer.Option(help="Local HTTP server port.")
    ] = 8000,
    open_browser: Annotated[
        bool, typer.Option(help="Open the website in the default browser.")
    ] = False,
) -> None:
    """Serve an existing generated website."""
    resolved = settings(config, output, None)
    root = root.resolve()
    site = (root / resolved.output).resolve()

    if (
        site == root
        or not site.is_relative_to(root)
        or ".git" in site.relative_to(root).parts
        or not (site / "index.html").is_file()
        or not (site / ".websitize").is_file()
        or (site / ".websitize").read_text(encoding="utf-8")
        != "Websitize\n"
    ):
        typer.echo(
            f"No generated website at {site}. Run build first.",
            err=True,
        )
        raise typer.Exit(1)

    handler = partial(SimpleHTTPRequestHandler, directory=site)

    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        typer.echo(url)

        if open_browser:
            webbrowser.open(url)

        try:
            server.serve_forever()

        except KeyboardInterrupt:
            pass


def create_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)

    typer.echo(f"Created: {path}")


@app.command()
def init(
    path: Annotated[
        Path, typer.Argument(help="Configuration file destination.")
    ] = Path("websitize.yml"),
    gh_pages: Annotated[
        bool,
        typer.Option(
            help="Generate a GitHub Pages deployment workflow (pages.yml).",
        ),
    ] = False,
) -> None:
    """Create a configuration and optionally a Pages workflow."""
    resources = files("websitize").joinpath("resources")
    workflow = Path(".github/workflows/pages.yml")

    try:
        if gh_pages:
            root = Path.cwd().resolve()
            config = path.resolve()

            if (
                not config.is_relative_to(root)
                or ".git" in config.relative_to(root).parts
                or config == workflow.resolve()
            ):
                raise ValueError(
                    "Configuration must be inside the source repository "
                    "and distinct from the workflow"
                )

            if workflow.exists() or workflow.is_symlink():
                raise FileExistsError(f"Already exists: {workflow}")

            if not workflow.resolve().is_relative_to(root):
                raise ValueError("Workflow must be inside the repository")

            config_path = config.relative_to(root).as_posix()

            if "${{" in config_path:
                raise ValueError("Invalid GitHub Actions configuration path")

            pages = (
                resources.joinpath("pages.yml")
                .read_text(encoding="utf-8")
                .replace(
                    "WEBSITIZE_CONFIG: websitize.yml",
                    f"WEBSITIZE_CONFIG: {json.dumps(config_path)}",
                    1,
                )
            )

        if gh_pages and path.is_file():
            typer.echo(f"Using existing configuration: {path}")

        else:
            template = (
                resources.joinpath("websitize.yml")
                .read_text(encoding="utf-8")
            )
            create_file(path, template)

        if gh_pages:
            create_file(workflow, pages)

    except (OSError, ValueError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error


@app.command()
def themes() -> None:
    """List bundled themes."""
    typer.echo("\n".join(available_themes()))


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    show_version: Annotated[bool, typer.Option("--version")] = False,
) -> None:
    """Generate static websites from Markdown collections."""
    if show_version:
        typer.echo(version("websitize"))
        raise typer.Exit()

    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
