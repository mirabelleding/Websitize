import json
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from websitize.builder import build
from websitize.config import Config, DocumentGroup, load_config


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()

    documents = {
        "README.md": "# Project\n\n[Changes](docs/CHANGELOG.md)\n",
        "docs/Architecture.md": "# Architecture\n",
        "docs/CONTRIBUTING.md": "# Contributing\n\n## Setup\n",
        "docs/CHANGELOG.md": "# Changelog\n",
        "docs/FAQ.md": "# FAQ\n",
        "docs/Reference.md": "# Reference\n",
    }

    for path, markdown in documents.items():
        (tmp_path / path).write_text(markdown, encoding="utf-8")

    return tmp_path


def test_document_groups(root: Path) -> None:
    path = root / "websitize.yml"
    path.write_text(
        """
source:
  order:
    - docs/Architecture.md
    - group: Development & Releases
      documents:
        - README.md
        - docs/CONTRIBUTING.md
        - docs/CHANGELOG.md
        - docs/missing.md
    - docs/CONTRIBUTING.md
    - group: Empty
      documents:
        - docs/Architecture.md
        - docs/missing.md
    - group: Further reading
      documents:
        - docs/FAQ.md
        """,
        encoding="utf-8",
    )
    config = load_config(path)

    assert isinstance(config.source.order[1], DocumentGroup)
    assert build(root, config) == []

    site = root / config.output
    home = BeautifulSoup(
        (site / "index.html").read_text(),
        "html.parser",
    )
    labels = home.select(
        "nav .documents > li > .document-row > span:last-child"
    )
    assert [label.get_text() for label in labels] == [
        "README", "Architecture", "Development & Releases",
        "Further reading", "Reference",
    ]

    groups = home.select(".group-toggle")
    assert len(groups) == 2
    assert all(
        group["aria-expanded"] == "false"
        for group in groups
    )

    development = home.find(id=groups[0]["aria-controls"])
    assert development.has_attr("hidden")

    assert [
        link["href"] for link
        in development.select("a.document-row")
    ] == [
        "docs/CONTRIBUTING.html",
        "docs/CHANGELOG.html",
    ]

    assert home.select_one(
        'article a[href="docs/CHANGELOG.html"]'
    )

    assert not home.select_one("#active-outline")
    assert not (site / "Development & Releases.html").exists()

    index = json.loads((site / "search.json").read_text())
    assert [
        page["source"]
        for page in index
    ] == [
        "README.md",
        "docs/Architecture.md",
        "docs/CONTRIBUTING.md",
        "docs/CHANGELOG.md",
        "docs/FAQ.md",
        "docs/Reference.md",
    ]

    contributing = BeautifulSoup(
        (site / "docs/CONTRIBUTING.html").read_text(),
        "html.parser",
    )
    groups = contributing.select(".group-toggle")
    development = contributing.find(id=groups[0]["aria-controls"])

    assert groups[0]["aria-expanded"] == "true"
    assert groups[1]["aria-expanded"] == "false"

    assert not development.has_attr("hidden")
    assert development.select_one(
        'a.document-row[href="CHANGELOG.html"]'
    )

    assert development.select_one(
        '.outline-toggle[aria-current="page"][aria-expanded="true"]'
    )

    assert development.select_one('#active-outline a[href="#setup"]')
    assert len(contributing.select('[aria-current="page"]')) == 1

    changelog = BeautifulSoup(
        (site / "docs/CHANGELOG.html").read_text(),
        "html.parser",
    )

    assert changelog.select_one(
        '.group-toggle[aria-expanded="true"]'
    )

    assert changelog.select_one(
        '.document-group .document-row.selected[aria-current="page"]'
    )

    assert not changelog.select_one(".outline-toggle")


def test_flat_document_order(root: Path) -> None:
    config = Config(source={
        "order": [
            "docs/Reference.md",
            "docs/missing.md",
            "docs/FAQ.md",
        ],
    })
    assert build(root, config) == []

    home = BeautifulSoup(
        (root / config.output / "index.html").read_text(),
        "html.parser",
    )
    labels = home.select(
        "nav .documents > li > .document-row > span:last-child"
    )

    assert [label.get_text() for label in labels] == [
        "README", "Reference", "FAQ", "Architecture",
        "Changelog", "Contributing",
    ]
    assert not home.select_one(".group-toggle")


@pytest.mark.parametrize("group", [
    {"group": "", "documents": ["docs/FAQ.md"]},
    {"group": "Development", "documents": []},
    {"group": "Development"},
    {"group": "Development", "documents": [1]},
])
def test_invalid_document_group(group: dict) -> None:
    with pytest.raises(ValueError):
        Config(source={"order": [group]})
