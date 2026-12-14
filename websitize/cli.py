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
    root: Path = Path("."),
    config: Path | None = None,
    output: str | None = None,
    theme: Annotated[str | None, typer.Option()] = None,
    css: Annotated[
        Path | None, typer.Option(help="Custom CSS file.")
    ] = None,
) -> None:
    """Generate a static website."""
    run_build(root, settings(config, output, theme), css)


@app.command()
def serve(
    root: Path = Path("."),
    config: Path | None = None,
    output: str | None = None,
    port: int = 8000,
    open_browser: bool = False,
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


@app.command()
def init(path: Path = typer.Argument(Path("websitize.yml"))) -> None:
    """Create an optional configuration file."""

    try:
        template = (
            files("websitize")
            .joinpath("resources", "websitize.yml")
            .read_text(encoding="utf-8")
        )
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("x", encoding="utf-8") as stream:
            stream.write(template)

    except OSError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error

    typer.echo(f"Created: {path}")


@app.command()
def themes() -> None:
    """List bundled themes."""
    typer.echo("\n".join(available_themes()))


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    show_version: Annotated[bool, typer.Option("--version")] = False,
) -> None:
    if show_version:
        typer.echo(version("websitize"))
        raise typer.Exit()

    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
