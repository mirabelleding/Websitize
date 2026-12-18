from pathlib import Path
from unittest.mock import MagicMock

import pytest
import websitize.cli as cli
from bs4 import BeautifulSoup
from typer.testing import CliRunner
from websitize.builder import build, discover
from websitize.cli import app
from websitize.config import Config, Project


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    (root / "README.md").write_text("# Project\n", encoding="utf-8")

    return root


@pytest.mark.parametrize("output", [".", "../outside", ])
def test_reject_unsafe_output(project: Path, output: str) -> None:
    with pytest.raises(ValueError, match="Output"):
        build(project, Config(output=output))

    assert not (project.parent / "outside").exists()
    assert (project / "README.md").read_text() == "# Project\n"


@pytest.mark.parametrize("output", [
    ".git", ".git/site", "nested/.git/site", ".GIT/site",
])
def test_reject_git_output(project: Path, output: str) -> None:
    with pytest.raises(ValueError):
        build(
            project,
            Config(output=output),
        )

    assert set(project.iterdir()) == {project / "README.md"}


def test_reject_git_output_symlink(project: Path) -> None:
    metadata = project / ".git"
    metadata.mkdir()

    head = metadata / "HEAD"
    head.write_text("ref: refs/heads/main\n")

    alias = project / "metadata"
    alias.symlink_to(
        metadata,
        target_is_directory=True,
    )

    with pytest.raises(ValueError):
        build(
            project,
            Config(output="metadata/site"),
        )

    assert set(metadata.iterdir()) == {head}
    assert head.read_text() == "ref: refs/heads/main\n"


@pytest.mark.parametrize("entry", ["missing.md", "README.txt"])
def test_reject_invalid_entry(project: Path, entry: str) -> None:
    (project / "README.txt").touch()
    config = Config(
        source={"entry": entry}
    )

    with pytest.raises(ValueError, match="Invalid entry document"):
        build(project, config)

    assert not (project / "build").exists()


def test_reject_entry_inside_output(project: Path) -> None:
    output = project / "site"
    output.mkdir()
    (output / "README.md").write_text("# Generated\n")

    config = Config(
        output="site",
        source={"entry": "site/README.md"}
    )

    with pytest.raises(ValueError, match="Entry document cannot"):
        discover(project, config, output)


def test_reject_duplicate_destinations(project: Path) -> None:
    (project / "index.md").write_text(
        "# Duplicate homepage\n"
    )
    config = Config(source={"include": ["*.md"]})

    with pytest.raises(ValueError, match="same page"):
        build(project, config)

    assert not (project / config.output).exists()


def test_restore_site_after_failed_swap(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = Config(
        project={"repository": None}
    )
    build(project, config)

    output = project / config.output
    original = {
        path.relative_to(output): path.read_bytes()
        for path in output.rglob("*")
        if path.is_file()
    }
    (project / "README.md").write_text("# Changed\n")
    rename = Path.rename

    def fail_staging_swap(self: Path, target: Path) -> Path:
        if self.name == "site" and Path(target) == output:
            raise OSError("simulated staging swap failure")

        return rename(self, target)

    monkeypatch.setattr(
        Path,
        "rename",
        fail_staging_swap,
    )

    with pytest.raises(
        OSError,
        match="staging swap failure"
    ):
        build(project, config)

    restored = {
        path.relative_to(output): path.read_bytes()
        for path in output.rglob("*")
        if path.is_file()
    }
    assert restored == original
    assert set(output.parent.iterdir()) == {output}


def test_invalid_repository() -> None:
    with pytest.raises(
        ValueError,
        match="Expected an HTTP"
    ):
        Project(repository="file:///local/project")


def test_link_diagnostics(project: Path) -> None:
    docs = project / "docs"
    docs.mkdir()

    (docs / "guide.md").write_text("# Guide\n")
    (project / "LICENSE").write_text("License\n")
    (project / "README.md").write_text(
        "# Project\n\n"
        "[Outside](../outside.txt)\n\n"
        "[Local anchor](#missing)\n\n"
        "[Document anchor](docs/guide.md#missing)\n\n"
        "[Unpublished](LICENSE)\n\n"
        "[Missing](missing.txt)\n",
    )
    config = Config(project={"repository": None})
    warnings = build(project, config)

    assert set(warnings) == {
        "README.md: outside source tree: ../outside.txt",
        "README.md: missing anchor: #missing",
        "README.md: missing anchor: docs/guide.md#missing",
        "README.md: unpublished target: LICENSE",
        "README.md: missing target: missing.txt",
    }
    page = BeautifulSoup(
        (project / config.output / "index.html").read_text(),
        "html.parser",
    )
    article = page.select_one("article")
    assert article is not None

    outside = article.find("a", string="Outside")
    assert (
        outside is not None
        and not outside.has_attr("href")
    )
    assert article.select_one(
        'a[href="docs/guide.html#missing"]'
    )


def test_cli_build_failure(project: Path) -> None:
    result = CliRunner().invoke(app, [
        "build", "--root", str(project), "--output", ".",
    ])
    assert result.exit_code == 1, result.output
    assert "Output must be a dedicated directory" in result.output


def test_cli_build_warning(project: Path) -> None:
    (project / "README.md").write_text(
        "# Project\n\n[Missing](x.md)"
    )
    result = CliRunner().invoke(
        app,
        [
            "build", "--root",
            str(project)
        ],
    )

    assert result.exit_code == 0, result.output
    assert (
        "Warning: README.md: missing target: x.md"
        in result.output
    )


def test_serve_browser_and_interrupt(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    build(project)

    server = MagicMock()
    server.__enter__.return_value = server
    server.server_port = 8765
    server.serve_forever.side_effect = KeyboardInterrupt

    factory = MagicMock(return_value=server)
    browser = MagicMock()

    monkeypatch.setattr(
        cli,
        "ThreadingHTTPServer",
        factory,
    )
    monkeypatch.setattr(
        cli.webbrowser,
        "open",
        browser,
    )
    result = CliRunner().invoke(
        app,
        [
            "serve", "--root",
            str(project),
            "--port", "8765",
            "--open-browser",
        ]
    )
    assert result.exit_code == 0, result.output

    browser.assert_called_once_with("http://127.0.0.1:8765")
    server.serve_forever.assert_called_once()
    server.__exit__.assert_called_once()


def test_cli_version(
    monkeypatch: pytest.MonkeyPatch
) -> None:
    version = MagicMock(return_value="1.2.3")

    monkeypatch.setattr(
        cli,
        "version",
        version,
    )
    result = CliRunner().invoke(
        app, ["--version"]
    )

    assert result.exit_code == 0, result.output
    assert result.output.strip() == "1.2.3"

    version.assert_called_once_with("websitize")
