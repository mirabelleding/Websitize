from pathlib import Path
from unittest.mock import MagicMock

import pytest
from bs4 import BeautifulSoup

import websitize.config as settings
import websitize.repository as repository
from websitize.builder import build
from websitize.config import Config, Project, RepositoryLinks
from websitize.repository import repository_url, source_url


@pytest.mark.parametrize(("remote", "expected"), [
    ("https://example.org/group/subgroup/project.git",
     "https://example.org/group/subgroup/project"),
    ("git@code.example.org:team/project.git",
     "https://code.example.org/team/project"),
    ("code.example.org:team/project.git",
     "https://code.example.org/team/project"),
    ("ssh://user@code.example.org:2222/team/project.git",
     "https://code.example.org/team/project"),
    ("http://localhost:8080/project.git",
     "http://localhost:8080/project"),
    ("https://[::1]:8080/team/project.git",
     "https://[::1]:8080/team/project"),
    ("https://user:secret@example.org/team/a%20project.git",
     "https://example.org/team/a%20project"),
])
def test_normalize_repository(remote: str, expected: str) -> None:
    assert repository_url(remote) == expected


@pytest.mark.parametrize("remote", [
    "", "../local", "file:///local/repo", "javascript:alert(1)",
    "https://", "https://example.org", "https://example.org/",
    "https://example.org/a/repo?token=secret",
    "https://example.org/a/repo#fragment",
    "https://example.org/a/repo?",
    "https://example.org/a/repo#",
    "https://example.org/a/%2e%2e/repo",
    "https://example.org/a/%2Fsecret",
    "https://example.org/a/repo%0a",
    "https://example.org/a/repo%zz",
    "https://example.org/a/repo%ff",
    "https://example.org/a//repo",
    "https://example.org/a/.git",
    "https://example.org/a/repo\\secret",
    "https://example.org/a/repo name",
    "https://example.org:bad/a/repo",
    "https://[bad/a/repo",
    "https://invalid!host/a/repo",
])
def test_reject_repository(remote: str) -> None:
    assert repository_url(remote) is None


@pytest.mark.parametrize("template", [
    "https://other.example/{path}",
    "{repository}/fixed",
    "{repository}/{path}/{unknown}",
    "{repository}/{path!r}",
    "{repository}/{path[0]}",
    "{repository}/{path:20}",
    "{repository}/{{path}}",
    "{repository}/{path",
    "{repository}/bad path/{path}",
    "{repository}\\{path}",
    "{repository}/{path}\n",
    "{repository}@other.example/{path}",
])
def test_invalid_template(template: str) -> None:
    with pytest.raises(ValueError, match="Invalid repository link"):
        RepositoryLinks(file=template)

    links = RepositoryLinks()

    with pytest.raises(ValueError, match="Invalid repository link"):
        links.directory = template


def test_source_url_encoding() -> None:
    assert source_url(
        "https://code.example.org/team/project",
        "feature/a+b", "docs/é #?.md",
        "{repository}/source/{revision}/{path}",
    ) == (
        "https://code.example.org/team/project/source/"
        "feature%2Fa%2Bb/docs/%C3%A9%20%23%3F.md"
    )
    assert source_url(
        "https://code.example.org/team/project",
        "ignored", "docs/guide.md",
        "{repository}?file={path}",
    ) == "https://code.example.org/team/project?file=docs/guide.md"


def test_resolve_origin(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    git = MagicMock(side_effect=[
        "https://user:secret@code.example.org/group/project.git", "abc123",
    ])
    monkeypatch.setattr(
        settings,
        "git",
        git,
    )
    project = Project(
        namespace="Lab", repository_icon=None,
        links={
            "file": "{repository}/source/{revision}/{path}"
        },
    )
    resolved = settings.resolve_project(tmp_path, project)

    assert resolved.repository == "https://code.example.org/group/project"
    assert resolved.revision == "abc123"
    assert resolved.title == "project"

    assert resolved.namespace == "Lab"
    assert resolved.repository_icon is None

    assert resolved.links == project.links
    assert project.repository == "auto"
    assert project.revision is None


@pytest.mark.parametrize("remote", [None, "file:///tmp/local/repo"])
def test_unavailable_origin(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    remote: str | None,
) -> None:
    git = MagicMock(
        side_effect=[remote, None]
    )
    monkeypatch.setattr(
        settings,
        "git", git,
    )
    resolved = settings.resolve_project(tmp_path, Project())

    assert resolved.repository is None
    assert resolved.title == tmp_path.name
    assert resolved.revision == "HEAD"


def test_git_unavailable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = MagicMock(side_effect=FileNotFoundError)

    monkeypatch.setattr(
        repository.subprocess,
        "run", run,
    )
    assert repository.git(
        tmp_path,
        "rev-parse", "HEAD"
    ) is None


def test_repository_link_templates(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "assets").mkdir()

    (tmp_path / "assets/data file.txt").write_text("data")
    (tmp_path / "docs/guide.md").write_text("# Guide\n\n## Details\n")

    (tmp_path / "README.md").write_text(
        "# Project\n\n"
        "[Guide](docs/guide.md#details)\n\n"
        "[Data](assets/data%20file.txt?raw=1#line)\n\n"
        "[Directory](assets/)\n",
    )

    base = "https://code.example.org/group/project"
    config = Config(
        project={
            "repository": base,
            "revision": "feature/docs",
            "links": {
                "file": "{repository}?file={path}&ref={revision}",
                "directory": "{repository}/browse/{revision}/{path}",
            },
            "repository_icon": None,
        }
    )
    assert build(tmp_path, config) == []

    site = tmp_path / config.output
    home = BeautifulSoup(
        (site / "index.html")
        .read_text(),
        "html.parser",
    )
    guide = BeautifulSoup(
        (site / "docs/guide.html")
        .read_text(),
        "html.parser",
    )

    assert home.select_one(".repo-link")["href"] == base
    assert not home.select_one(
        ".repo-link svg, .repo-link img"
    )

    assert home.select_one("footer a")["href"] == (
        f"{base}?file=README.md&ref=feature%2Fdocs"
    )
    assert guide.select_one("footer a")["href"] == (
        f"{base}?file=docs/guide.md&ref=feature%2Fdocs"
    )

    links = {
        a.get_text(): a["href"]
        for a in home.select("article a[href]")
    }

    assert links["Guide"] == "docs/guide.html#details"
    assert links["Data"] == (
        f"{base}?file=assets/data%20file.txt&ref=feature%2Fdocs&raw=1#line"
    )
    assert links["Directory"] == f"{base}/browse/feature%2Fdocs/assets"


def test_custom_repository_icon(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()

    (tmp_path / "README.md").write_text("# Project\n")
    (tmp_path / "docs/guide.md").write_text("# Guide\n")

    logo = tmp_path / "logo mark.svg"
    logo.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')

    config = Config(
        project={
            "repository": "https://code.example.org/team/project",
            "repository_icon": logo.name,
        }
    )
    assert build(tmp_path, config) == []

    site = tmp_path / config.output
    assert (
        site / "_assets" / logo.name
    ).read_bytes() == logo.read_bytes()

    for output, expected in [
        ("index.html", "_assets/logo%20mark.svg"),
        ("docs/guide.html", "../_assets/logo%20mark.svg"),
    ]:
        page = BeautifulSoup(
            (site / output)
            .read_text(),
            "html.parser",
        )

        assert page.select_one(".repo-link img")["src"] == expected

        assert not page.select_one(".repo-link svg")

    config.project.repository_icon = "github"
    assert build(tmp_path, config) == []

    home = BeautifulSoup(
        (site / "index.html")
        .read_text(),
        "html.parser",
    )

    assert home.select_one(".repo-link svg")
    assert not home.select_one(".repo-link img")
    assert not (site / "_assets" / logo.name).exists()


@pytest.mark.parametrize("icon", [
    "../outside.svg", "missing.svg",
    "README.md", ".git/logo.svg",
    "build/website/logo.svg",
    "external.svg", "/tmp/logo.svg",
])
def test_invalid_repository_icon(
    tmp_path: Path,
    icon: str,
) -> None:
    root = tmp_path / "project"
    root.mkdir()

    (root / "README.md").write_text("# Project\n")
    (root / ".git").mkdir()
    (root / ".git/logo.svg").touch()

    outside = tmp_path / "outside.svg"
    outside.touch()

    (root / "external.svg").symlink_to(outside)
    config = Config(
        project={
            "repository": "https://code.example.org/team/project",
        }
    )
    assert build(root, config) == []

    site = root / config.output
    page = site / "index.html"
    original = page.read_bytes()

    (site / "logo.svg").touch()
    config.project.repository_icon = icon

    with pytest.raises(ValueError, match="Invalid repository icon"):
        build(root, config)

    assert page.read_bytes() == original


def test_icon_without_repository(
    tmp_path: Path,
) -> None:
    (tmp_path / "README.md").write_text("# Project\n")

    config = Config(
        project={
            "repository": None, "repository_icon": "missing.svg",
        }
    )
    assert build(tmp_path, config) == []

    page = BeautifulSoup(
        (tmp_path / config.output / "index.html").read_text(),
        "html.parser",
    )
    assert page.select_one(".repo-link[hidden]")
    assert page.select_one("footer:not([hidden]) .attribution")

    assert not page.select_one("footer > a")
    assert not page.select_one(".repo-link svg, .repo-link img")
