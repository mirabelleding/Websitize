from pathlib import Path

import pytest

from websitize.document import parse_document


@pytest.mark.parametrize("trusted_html", [False, True])
def test_fenced_math(tmp_path: Path, trusted_html: bool) -> None:
    equation = (
        r"\begin{aligned}" "\n"
        r"x &= \sum_{i:t_i < t} a_i \\" "\n"
        r"y &= \text{<tag>}" "\n"
        r"\end{aligned}"
    )
    source = "README.md"
    (tmp_path / source).write_text(
        f"# Math\n\n```math\n{equation}\n```\n\n"
        f"$$\n{equation}\n$$\n\n"
        r"Inline $x^2$ and `math`." "\n\n"
        "```python\nprint('math')\n```\n\n"
        "````markdown\n```math\nx^2\n```\n````\n\n"
        "```mermaid\ngraph TD\nA --> B\n```\n",
        encoding="utf-8",
    )
    document = parse_document(
        tmp_path, source, source, trusted_html,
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
def test_math_fence_variants(tmp_path: Path, fence: str) -> None:
    source = "README.md"
    (tmp_path / source).write_text(
        f"> {fence}math\n> x^2\n> {fence}\n\n"
        f"{fence}math\n\n{fence}\n",
        encoding="utf-8",
    )
    document = parse_document(tmp_path, source, source, False)
    assert document.body.select_one("blockquote div.math")
    assert len(document.body.select("div.math")) == 2
