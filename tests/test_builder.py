import json
import shutil
from importlib.resources import files
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import websitize.builder as builder
import websitize.cli as cli
import websitize.config as settings
from bs4 import BeautifulSoup
from typer.testing import CliRunner
from websitize.builder import build
from websitize.cli import app
from websitize.config import Config, available_themes
from websitize.repository import repository_url


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text(
        "# Project\n\n[Guide](docs/guide.md#detail-1)\n\n"
        "![Image](diagram.png)\n\n<script>alert(1)</script>\n",
        encoding="utf-8",
    )
    (tmp_path / "diagram.png").write_bytes(b"image")
    (tmp_path / "docs/guide.md").write_text(
        "# Guide\n\n## Section\n\n#### Detail\n\n"
        "```markdown\n# Not a heading\n```\n\n### Detail\n\n"
        "[Home](../README.md)\n\n$x^2$\n\n"
        "$$\n\\sum_i x_i\n$$\n\n"
        "```mermaid\ngraph TD\nA --> B\n```\n\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n",
        encoding="utf-8",
    )

    return tmp_path


@pytest.mark.parametrize("theme", available_themes())
def test_build(root: Path, theme: str) -> None:
    config = Config(theme=theme)
    config.project.repository = None
    assert build(root, config) == []

    site = root / config.output
    home = BeautifulSoup(
        (site / "index.html").read_text(),
        "html.parser",
    )
    guide = BeautifulSoup(
        (site / "docs/guide.html").read_text(),
        "html.parser",
    )

    assert home.select_one(
        'article a[href="docs/guide.html#detail-1"]',
    )
    assert home.select_one(
        'article img[src="_assets/diagram.png"]'
    )
    assert not home.select_one("article script")
    assert home.select_one(".repo-link[hidden]")
    assert guide.select_one('article a[href="../index.html"]')
    assert guide.select_one('link[href="../theme.css"]')
    assert (
        [
            tag["id"] for tag
            in guide.select("article :is(h1,h2,h3,h4)")
        ]
        ==
        [
            "guide", "section", "detail", "detail-1"
        ]
    )

    assert len(
        guide.select("article .math")
    ) == 2
    assert guide.select_one("code.language-mermaid")
    assert guide.select_one("article table")
    assert guide.select_one("nav .outline .outline")

    assert (site / "_assets/diagram.png").read_bytes() == b"image"
    assert len(
        json.loads((site / "search.json").read_text())
    ) == 2
    assert (site / ".nojekyll").exists()
    assert (site / "theme.css").exists()

    assert home.select_one("footer:not([hidden]) .attribution")
    assert guide.select_one("footer:not([hidden]) .attribution")
    assert not home.select_one("footer > a")
    assert not guide.select_one("footer > a")


@pytest.mark.parametrize(("setting", "expected"), [
    ("", True),
    ("attribution: true\n", True),
    ("attribution: false\n", False),
])
def test_attribution_config(
    root: Path,
    setting: str,
    expected: bool,
) -> None:
    path = root / "websitize.yml"
    path.write_text(setting)
    assert cli.load_config(path).attribution is expected


@pytest.mark.parametrize("repository", [
    None, "https://example.org/team/project",
])
@pytest.mark.parametrize("enabled", [False, True])
def test_attribution(
    root: Path,
    repository: str | None,
    enabled: bool,
) -> None:
    config = Config(
        project={"repository": repository},
        attribution=enabled,
    )
    assert build(root, config) == []
    site = root / config.output

    for output in ("index.html", "docs/guide.html"):
        page = BeautifulSoup(
            (site / output).read_text(), "html.parser",
        )
        footer = page.select_one("footer")
        assert footer.has_attr("hidden") == (
            not repository and not enabled
        )

        source_link = footer.select_one(":scope > a")
        assert bool(source_link) == bool(repository)

        attribution = footer.select_one(".attribution")
        assert bool(attribution) == enabled

        if enabled:
            assert " ".join(attribution.stripped_strings) == (
                "Rendered via Websitize · Developed by "
                "mirabelleding@MI77-LAB"
            )

            tool = attribution.select_one(".attribution-tool")
            author = attribution.select_one(".attribution-author")
            assert tool["href"] == (
                "https://github.com/mirabelleding/Websitize"
            )
            assert author["href"] == (
                "https://github.com/mirabelleding"
            )


def test_rebuild(root: Path) -> None:
    build(root)
    (root / "docs/guide.md").unlink()
    warnings = build(root)

    assert warnings
    assert not (root / "build/website/docs/guide.html").exists()


def test_failed_build_preserves_site(root: Path) -> None:
    build(root)
    page = root / "build/website/index.html"
    original = page.read_bytes()

    with pytest.raises(FileNotFoundError):
        build(root, css=Path("missing.css"))

    assert page.read_bytes() == original


def test_unowned_output(root: Path) -> None:
    output = root / "site"
    output.mkdir()
    (output / "keep.txt").write_text("keep")

    with pytest.raises(ValueError, match="unowned"):
        build(root, Config(output="site"))

    assert (output / "keep.txt").exists()


@pytest.mark.parametrize("url", [
    "https://github.com/user/project.git",
    "git@github.com:user/project.git",
    "ssh://git@github.com/user/project.git",
])
def test_repository_url_defaults(url: str) -> None:
    assert repository_url(url) == "https://github.com/user/project"


def test_cli(root: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(
        app,
        ["build", "--root", str(root)],
    )

    assert result.exit_code == 0, result.output
    assert runner.invoke(
        app,
        ["themes"],
    ).output.splitlines() == list(
        available_themes()
    )


def test_repository_links(root: Path) -> None:
    (root / "LICENSE").write_text("License")
    (root / "README.md").write_text("# Project\n\n[License](LICENSE)")
    config = Config(
        project={
            "repository": "https://github.com/example/project",
            "revision": "test-sha",
        }
    )
    assert build(root, config) == []

    page = BeautifulSoup(
        (root / "build/website/index.html").read_text(),
        "html.parser",
    )
    assert page.select_one(
        'article a[href$="/blob/test-sha/LICENSE"]',
    )
    assert page.select_one('.repo-link:not([hidden])')


def test_invalid_theme(root: Path) -> None:
    result = CliRunner().invoke(
        app, [
            "build", "--root",
            str(root),
            "--theme", "unknown",
        ]
    )
    assert result.exit_code == 1
    assert "Error:" in result.output


def test_custom_css(root: Path) -> None:
    custom = root / "custom.css"
    custom.write_text("article { color: red; }")

    result = CliRunner().invoke(app, [
        "build", "--root", str(root), "--theme", "mi77",
        "--css", str(custom),
    ])
    assert result.exit_code == 0, result.output

    stylesheet = root / "build/website/theme.css"
    assert stylesheet.read_text().endswith(custom.read_text())


def test_serve_requires_build(root: Path) -> None:
    result = CliRunner().invoke(
        app,
        [
            "serve", "--root",
            str(root),
        ]
    )

    assert result.exit_code == 1
    assert "Run build first" in result.output
    assert not (root / "build").exists()


def test_serve_and_chain(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(root)

    server = MagicMock()
    server.__enter__.return_value = server
    server.server_port = 7777

    monkeypatch.setattr(
        cli, "ThreadingHTTPServer", lambda *args: server,
    )
    browser = MagicMock()
    monkeypatch.setattr(
        cli.webbrowser,
        "open",
        browser,
    )
    runner = CliRunner()
    result = runner.invoke(
        app,
        ["build", "serve"],
    )
    assert result.exit_code == 0, result.output

    server.serve_forever.assert_called_once()
    browser.assert_not_called()

    page = root / "build/website/index.html"
    page.write_text("unchanged")
    result = runner.invoke(app, ["serve"])

    assert result.exit_code == 0, result.output
    assert page.read_text() == "unchanged"


def test_chain_custom_output(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(root)
    server = MagicMock()
    server.__enter__.return_value = server
    server.server_port = 7777

    factory = MagicMock(return_value=server)
    monkeypatch.setattr(cli, "ThreadingHTTPServer", factory)
    result = CliRunner().invoke(
        app, [
            "build", "--output", "site",
            "serve", "--output", "site",
            "--port", "8080",
        ]
    )
    assert result.exit_code == 0, result.output
    assert factory.call_args.args[0] == ("127.0.0.1", 8080)
    assert (
        factory.call_args.args[1].keywords["directory"]
        == root / "site"
    )
    assert not (root / "build").exists()


@pytest.mark.parametrize("extension", [".yml", ".yaml"])
def test_explicit_config(
    root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    extension: str,
) -> None:
    monkeypatch.chdir(root)

    (root / "websitize.yml").write_text("invalid: true\n")
    runner = CliRunner()
    result = runner.invoke(app, ["build"])

    assert result.exit_code == 0, result.output
    assert build(root) == []

    config = tmp_path.parent / f"{tmp_path.name}-custom{extension}"
    config.write_text("theme: mi77\noutput: site\n")
    result = runner.invoke(
        app,
        [
            "build", "--config",
            str(config),
            "--theme", "default",
        ]
    )

    assert result.exit_code == 0, result.output
    assert (
        root / "site/index.html"
    ).is_file()
    assert (
        root / "site/theme.css"
    ).read_bytes() == (
        root / "build/website/theme.css"
    ).read_bytes()


def test_missing_config(root: Path) -> None:
    result = CliRunner().invoke(
        app,
        [
            "build", "--root",
            str(root),
            "--config",
            str(root / "websitize.yml"),
        ],
    )
    assert result.exit_code == 1
    assert "Error:" in result.output
    assert not (root / "build").exists()


def test_init_default(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(root)

    runner = CliRunner()
    result = runner.invoke(
        app, ["init"],
    )
    assert result.exit_code == 0, result.output

    path = root / "websitize.yml"
    assert cli.load_config(path) == Config()
    assert not (root / "websitize.yaml").exists()

    original = path.read_bytes()
    template = (
        files("websitize")
        .joinpath("resources", "websitize.yml")
        .read_bytes()
    )
    assert original == template
    assert b"# Pass this file explicitly" in original

    result = runner.invoke(app, ["init"])
    assert result.exit_code == 1
    assert path.read_bytes() == original


@pytest.mark.parametrize("extension", [".yml", ".yaml"])
def test_init_path(root: Path, extension: str) -> None:
    path = root / f"website/custom{extension}"

    runner = CliRunner()
    result = runner.invoke(
        app,
        ["init", str(path)],
    )
    assert result.exit_code == 0, result.output

    original = path.read_bytes()
    assert cli.load_config(path) == Config()

    result = runner.invoke(
        app,
        ["init", str(path)],
    )
    assert result.exit_code == 1
    assert path.read_bytes() == original


def test_serve_explicit_config(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(root)

    config = root / "custom.yml"
    config.write_text("output: site\n")

    server = MagicMock()
    server.__enter__.return_value = server
    server.server_port = 7777

    factory = MagicMock(return_value=server)
    monkeypatch.setattr(cli, "ThreadingHTTPServer", factory)

    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "build", "--config", str(config),
            "serve", "--config", str(config),
        ],
    )
    assert result.exit_code == 0, result.output
    assert (
        factory.call_args.args[1].keywords["directory"]
        == root / "site"
    )


def test_dynamic_themes(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    resources = root / "resources"
    shutil.copytree(
        files("websitize").joinpath("resources"),
        resources,
    )
    styles = resources / "themes"

    for stylesheet in styles.glob("*.css"):
        if stylesheet.name != "default.css":
            stylesheet.unlink()

    violet = styles / "violet.css"
    violet.write_text(":root { --accent: violet; }", encoding="utf-8")

    (styles / "notes.txt").touch()
    (styles / "directory.css").mkdir()

    monkeypatch.setattr(settings, "files", lambda _: root)
    monkeypatch.setattr(builder, "files", lambda _: root)

    assert available_themes() == ("default", "violet")
    assert Config(theme="violet").theme == "violet"

    result = CliRunner().invoke(
        app, ["themes"],
    )
    assert result.exit_code == 0, result.output
    assert result.output == "default\nviolet\n"

    config = Config(theme="violet")
    assert build(root, config) == []
    assert (
        root / config.output / "theme.css"
    ).read_bytes() == (
        violet.read_bytes()
    )

    with pytest.raises(ValueError, match="Unknown theme"):
        Config(theme="../custom")


def test_template_escaping(root: Path) -> None:
    (root / "docs/guide.md").write_text(
        "# Guide & Details\n\n## A & B\n\n**Bold**\n",
        encoding="utf-8",
    )
    config = Config(project={
        "title": "<Project>",
        "namespace": "<Namespace>",
        "repository": None,
    })
    build(root, config)
    page = BeautifulSoup(
        (
            root / "build/website/docs/guide.html"
        ).read_text(),
        "html.parser",
    )
    assert page.title.get_text() == "Guide & Details · <Project>"

    assert page.select_one(".brand").get_text(" ", strip=True) == (
        "<Namespace> / <Project>"
    )
    assert page.select_one("nav .outline a").get_text() == "A & B"
    assert page.select_one("article strong").get_text() == "Bold"


@pytest.mark.parametrize("namespace", ["", "Lab"])
@pytest.mark.parametrize("namespace_url", [
    None, "https://example.org/team",
])
@pytest.mark.parametrize("repository", [
    None, "https://example.org/team/project",
])
def test_brand_links(
    root: Path,
    namespace: str,
    namespace_url: str | None,
    repository: str | None,
) -> None:
    config = Config(
        project={
            "title": "Project",
            "namespace": namespace,
            "namespace_url": namespace_url,
            "repository": repository,
        }
    )
    assert build(root, config) == []

    site = root / config.output

    for output, home in (
        ("index.html", "index.html"),
        ("docs/guide.html", "../index.html"),
    ):
        page = BeautifulSoup(
            (site / output).read_text(), "html.parser",
        )
        brand = page.select_one(".brand")
        title = brand.select_one("a.brand-project")

        assert title.get_text() == "Project"
        assert title["href"] == (repository or home)

        label = brand.select_one(".brand-namespace")

        if namespace:
            assert label.get_text() == namespace
            assert label.get("href") == namespace_url

        else:
            assert label is None


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "file:///tmp/profile", "../profile",
])
def test_invalid_namespace_url(url: str) -> None:
    with pytest.raises(ValueError):
        settings.Project(namespace_url=url)

@pytest.mark.parametrize("restrict_navigation", [False, True])
@pytest.mark.parametrize("zoom", [False, True])
def test_embedding(
    root: Path,
    restrict_navigation: bool,
    zoom: bool,
) -> None:
    config = Config(
        embedding={
            "restrict_navigation": restrict_navigation,
            "zoom": zoom,
        },
    )
    build(root, config)

    for output in ("index.html", "docs/guide.html"):
        page = BeautifulSoup(
            (root / config.output / output).read_text(),
            "html.parser",
        )

        assert page.html["data-embedding-navigation"] == (
            str(restrict_navigation).lower()
        )
        assert page.html["data-embedding-zoom"] == (
            str(zoom).lower()
        )