import json
from pathlib import Path
from urllib.parse import quote

from bs4 import BeautifulSoup
from websitize.builder import build
from websitize.config import Config


def test_section_search_index(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (
        tmp_path / "README.md"
    ).write_text(
        "# Project\n\nWelcome to the project.\n",
        encoding="utf-8",
    )

    source = "docs/a guide.md"

    (
        tmp_path / source
    ).write_text(
        "Introductory text.\n\n"
        "# Guide\n\nOverview text.\n\n"
        "## Excitation\n\nHistorical **intensity**.\n\n"
        "### Évaluation\n\nNumerical diagnostics.\n\n"
        "## Excitation\n\n```python\nfit_model()\n```\n\n"
        "<script>secret_script()</script>\n",
        encoding="utf-8",
    )
    config = Config()
    build(tmp_path, config)

    site = tmp_path / config.output
    index = json.loads(
        (site / "search.json")
        .read_text()
    )
    document = index[1]
    url = quote("docs/a guide.html")

    assert document == {
        "title": "Guide",
        "source": source,
        "url": url,
        "sections": [
            {
                "heading": "Guide", "url": url,
                "text": "Introductory text.",
            },
            {
                "heading": "Guide", "url": f"{url}#guide",
                "text": "Overview text.",
            },
            {
                "heading": "Excitation",
                "url": f"{url}#excitation",
                "text": "Historical intensity .",
            },
            {
                "heading": "Évaluation",
                "url": f"{url}#{quote('évaluation')}",
                "text": "Numerical diagnostics.",
            },
            {
                "heading": "Excitation",
                "url": f"{url}#excitation-1",
                "text": "fit_model()",
            },
        ],
    }
    page = BeautifulSoup(
        (site / "docs/a guide.html")
        .read_text(),
        "html.parser",
    )
    assert page.select_one("#search")["placeholder"] == "Search"
    assert page.select_one("#menu")["aria-controls"] == "sidebar"
    assert page.find(id="excitation-1")


def test_search_without_headings(tmp_path: Path) -> None:
    (
        tmp_path / "README.md"
    ).write_text(
        "A searchable paragraph.\n",
        encoding="utf-8",
    )
    config = Config()
    build(tmp_path, config)
    site = tmp_path / config.output
    index = json.loads(
        (site / "search.json")
        .read_text()
    )

    assert index[0]["sections"] == [
        {
            "heading": "README",
            "url": "index.html",
            "text": "A searchable paragraph.",
        }
    ]
