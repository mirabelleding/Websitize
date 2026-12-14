from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from websitize.builder import build
from websitize.config import Config


@pytest.mark.parametrize("trusted_html", [False, True])
def test_readme_html(tmp_path: Path, trusted_html: bool) -> None:
    (tmp_path / "README.md").write_text(
        "# Project\n\n"
        "[![Python](https://example.com/python.svg)](https://python.org)\n"
        "&nbsp;\n"
        "![License](https://example.com/license.svg)\n<br>\n"
        "![Tests](https://example.com/tests.svg)\n\n"
        "<details><summary>More</summary><p>Details</p></details>\n\n"
        "H<sub>2</sub>O and x<sup>2</sup> &copy;\n\n"
        "`<br>` and `&nbsp;`\n\n"
        "```html\n<script>example()</script>\n```\n\n"
        "- [x] Complete\n\n"
        "| Name | Value |\n|:---|---:|\n| x | 1 |\n\n"
        "$x^2$\n\n```mermaid\ngraph TD\nA --> B\n```\n",
        encoding="utf-8",
    )
    config = Config(source={"trusted_html": trusted_html})
    assert build(tmp_path, config) == []
    page = BeautifulSoup(
        (tmp_path / config.output / "index.html").read_text(),
        "html.parser",
    )
    article = page.select_one("article")
    assert len(article.select("img")) == 3
    assert article.select_one("p br")
    assert "\u00a0" in article.get_text()
    assert article.select_one("details summary").get_text() == "More"
    assert article.select_one("sub").get_text() == "2"
    assert article.select_one("sup").get_text() == "2"
    assert "©" in article.get_text()
    assert [
        code.get_text() for code in article.select("p code")
    ] == ["<br>", "&nbsp;"]
    assert "<script>example()</script>" in (
        article.select_one("pre code.language-html").get_text()
    )
    assert article.select_one(
        'input[type="checkbox"][disabled][checked]',
    )
    assert "text-align:right" in (
        article.select("td")[-1]["style"].replace(" ", "")
    )
    assert article.select_one(".math")
    assert article.select_one("code.language-mermaid")


@pytest.mark.parametrize("trusted_html", [False, True])
def test_html_sanitization(tmp_path: Path, trusted_html: bool) -> None:
    (tmp_path / "README.md").write_text(
        "# Project\n\n"
        '<script>alert(1)</script>\n\n'
        '<img src="https://example.com/a.png" onerror="alert(1)">\n\n'
        '<a href="javascript:alert(1)">Unsafe</a>\n\n'
        '<iframe src="https://example.com"></iframe>\n\n'
        '<p style="position:fixed">Text</p>\n',
        encoding="utf-8",
    )
    config = Config(source={"trusted_html": trusted_html})
    build(tmp_path, config)
    page = BeautifulSoup(
        (tmp_path / config.output / "index.html").read_text(),
        "html.parser",
    )

    for selector in (
        "article script", "article img[onerror]",
        'article a[href^="javascript:"]', "article iframe",
        "article p[style]",
    ):
        assert bool(page.select_one(selector)) == trusted_html

    if not trusted_html:
        assert "alert(1)" not in page.select_one("article").get_text()
