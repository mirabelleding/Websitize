import posixpath
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit, urlunsplit

import mistune
import nh3
from bs4 import BeautifulSoup
from mistune.plugins.math import render_block_math

from websitize.config import Project


@dataclass
class Heading:
    level: int
    title: str
    anchor: str
    children: list["Heading"] = field(default_factory=list)


@dataclass
class Document:
    source: str
    output: str
    title: str
    headings: list[Heading]
    body: BeautifulSoup


HTML_TAGS = {
    "a", "abbr", "b", "blockquote", "br", "caption", "code",
    "dd", "del", "details", "div", "dl", "dt", "em", "h1",
    "h2", "h3", "h4", "h5", "h6", "hr", "i", "img", "input",
    "kbd", "li", "mark", "ol", "p", "pre", "s", "samp", "small",
    "span", "strong", "sub", "summary", "sup", "table", "tbody",
    "td", "th", "thead", "tfoot", "tr", "u", "ul", "var", "wbr",
}
HTML_ATTRIBUTES = {
    "*": {"id", "class", "title", "align"},
    "a": {"href"},
    "img": {"src", "alt", "width", "height"},
    "input": {"checked"},
    "details": {"open"},
    "ol": {"start"},
    "td": {"colspan", "rowspan", "style"},
    "th": {"colspan", "rowspan", "scope", "style"},
}


class MarkdownRenderer(mistune.HTMLRenderer):
    def block_code(
        self, code: str, info: str | None = None,
    ) -> str:
        language = (info or "").split(maxsplit=1)

        if language and language[0] == "math":
            return render_block_math(self, code.rstrip("\n"))

        return super().block_code(code, info)


def parse_document(
    root: Path,
    source: str,
    entry: str,
    trusted_html: bool,
) -> Document:
    markdown = mistune.create_markdown(
        renderer=MarkdownRenderer(escape=False),
        plugins=[
            "table", "strikethrough",
            "task_lists", "url", "math",
        ],
    )
    html = markdown(
        (root / source)
        .read_text(encoding="utf-8")
    )

    if not trusted_html:
        html = nh3.clean(
            html,
            tags=HTML_TAGS,
            attributes=HTML_ATTRIBUTES,
            clean_content_tags={
                "script", "style", "iframe", "object", "template",
            },
            url_schemes={"http", "https", "mailto", "tel"},
            filter_style_properties={"text-align"},
            set_tag_attribute_values={
                "input": {"type": "checkbox", "disabled": ""},
            },
        )

    body = BeautifulSoup(html, "html.parser")
    headings = []
    used = {tag["id"] for tag in body.select("[id]")}

    for tag in body.select("h1, h2, h3, h4, h5, h6"):
        title = tag.get_text()
        base = (
            re.sub(
                r"[^\w\- ]",
                "",
                title.lower(),
            )
            .replace(" ", "-")
        )
        anchor = base or "section"
        suffix = 1

        while anchor in used:
            anchor = f"{base or 'section'}-{suffix}"
            suffix += 1

        tag["id"] = anchor
        used.add(anchor)
        tag.insert(0, body.new_tag("a", attrs={
            "class": "heading-anchor",
            "href": f"#{quote(anchor)}",
            "aria-label": f"Permalink to {title}",
            "title": "Link to this section",
        }))
        headings.append(
            Heading(int(tag.name[1]), title, anchor)
        )

    output = (
        "index.html"
        if source == entry
        else str(PurePosixPath(source).with_suffix(".html"))
    )
    title = headings[0].title if headings else Path(source).stem

    return Document(source, output, title, headings, body)


def relative_url(origin: str, destination: str) -> str:
    return quote(
        posixpath.relpath(
            destination,
            posixpath.dirname(origin) or ".",
        )
    )


def rewrite_links(
    document: Document,
    documents: dict[str, Document],
    root: Path,
    staging: Path,
    project: Project,
) -> list[str]:
    warnings = []

    for tag in document.body.select("a[href], img[src]"):
        attr = "href" if tag.name == "a" else "src"
        original = str(tag[attr])
        url = urlsplit(original)

        if url.scheme or url.netloc:
            continue

        if not url.path:
            if (
                url.fragment
                and not document.body.find(id=unquote(url.fragment))
            ):
                warnings.append(
                    f"{document.source}: missing anchor: {original}"
                )

            continue

        target = posixpath.normpath(
            unquote(url.path).lstrip("/")
            if url.path.startswith("/")
            else posixpath.join(
                posixpath.dirname(document.source),
                unquote(url.path),
            )
        )
        local = (root / target).resolve()

        if (
            not local.is_relative_to(root)
            or ".git" in Path(target).parts
        ):
            warnings.append(
                f"{document.source}: outside source tree: {original}"
            )
            tag.attrs.pop(attr, None)

            continue

        if target in documents and tag.name == "a":
            destination = documents[target]
            path = relative_url(document.output, destination.output)

            if (
                url.fragment
                and not destination.body.find(
                    id=unquote(url.fragment),
                )
            ):
                warnings.append(
                    f"{document.source}: missing anchor: {original}"
                )

        elif not local.exists():
            warnings.append(
                f"{document.source}: missing target: {original}"
            )

            continue

        elif tag.name == "img" and local.is_file():
            asset = f"_assets/{target}"
            destination = staging / asset
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(local, destination)
            path = relative_url(document.output, asset)

        elif project.repository:
            kind = "tree" if local.is_dir() else "blob"
            path = (
                f"{project.repository}/{kind}/"
                f"{quote(project.revision or 'HEAD', safe='')}/"
                f"{quote(target)}"
            )

        else:
            warnings.append(
                f"{document.source}: unpublished target: {original}"
            )

            continue

        tag[attr] = urlunsplit((
            "", "", path, url.query, url.fragment,
        ))

    return warnings


def outline(headings: list[Heading]) -> list[Heading]:
    roots: list[Heading] = []
    stack: list[Heading] = []

    for heading in headings:
        node = Heading(heading.level, heading.title, heading.anchor)

        while stack and stack[-1].level >= node.level:
            stack.pop()

        (stack[-1].children if stack else roots).append(node)
        stack.append(node)

    return roots


@dataclass
class NavigationItem:
    active: bool
    href: str
    label: str
    headings: list[Heading]


def navigation(
    current: Document,
    documents: dict[str, Document],
    entry: str,
) -> list[NavigationItem]:
    items = []

    for document in documents.values():
        active = current.source == document.source
        href = relative_url(current.output, document.output)
        label = (
            "README"
            if document.source == entry == "README.md"
            else document.title
        )
        headings = document.headings

        if headings and headings[0].level == 1:
            headings = headings[1:]

        items.append(NavigationItem(
            active=active,
            href=href,
            label=label,
            headings=outline(headings),
        ))

    return items
