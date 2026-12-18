from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from websitize.builder import build
from websitize.config import Config
from websitize.page import parse_page


@pytest.mark.parametrize("trusted_html", [False, True])
def test_readme_html(tmp_path: Path, trusted_html: bool) -> None:
    (
        tmp_path / "README.md"
    ).write_text(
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
        (
            tmp_path / config.output / "index.html"
        ).read_text(),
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
    (
        tmp_path / "README.md"
    ).write_text(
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
        (
            tmp_path / config.output / "index.html"
        ).read_text(),
        "html.parser",
    )

    for selector in (
        "article script",
        "article img[onerror]",
        'article a[href^="javascript:"]',
        "article iframe",
        "article p[style]",
    ):
        assert bool(
            page.select_one(selector)
        ) == trusted_html

    if not trusted_html:
        assert "alert(1)" not in page.select_one("article").get_text()


@pytest.mark.parametrize("trusted_html", [False, True])
def test_fenced_math(
    tmp_path: Path,
    trusted_html: bool,
) -> None:
    equation = (
        r"\begin{aligned}" "\n"
        r"x &= \sum_{i:t_i < t} a_i \\" "\n"
        r"y &= \text{<tag>}" "\n"
        r"\end{aligned}"
    )

    source = "README.md"

    (
        tmp_path / source
    ).write_text(
        f"# Math\n\n```math\n{equation}\n```\n\n"
        f"$$\n{equation}\n$$\n\n"
        r"Inline $x^2$ and `math`." "\n\n"
        "```python\nprint('math')\n```\n\n"
        "````markdown\n```math\nx^2\n```\n````\n\n"
        "```mermaid\ngraph TD\nA --> B\n```\n",
        encoding="utf-8",
    )
    document = parse_page(
        tmp_path, source,
        source, trusted_html,
    )
    blocks = document.body.select("div.math")

    assert len(blocks) == 2
    assert all(
        block.get_text() == f"$$\n{equation}\n$$"
        for block in blocks
    )

    assert not document.body.select("pre > code.language-math")
    assert not document.body.select("div.math tag")

    assert document.body.select_one("span.math").get_text() == (
        r"\(x^2\)"
    )
    assert document.body.select_one("code.language-python")
    assert document.body.select_one("code.language-mermaid")

    example = document.body.select_one("code.language-markdown")
    assert example.get_text() == "```math\nx^2\n```\n"


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_math_fence_variants(
    tmp_path: Path,
    fence: str,
) -> None:
    source = "README.md"
    (
        tmp_path / source
    ).write_text(
        f"> {fence}math\n> x^2\n> {fence}\n\n"
        f"{fence}math\n\n{fence}\n",
        encoding="utf-8",
    )
    document = parse_page(
        tmp_path, source,
        source, False,
    )

    assert document.body.select_one("blockquote div.math")
    assert len(
        document
        .body
        .select("div.math")
    ) == 2
