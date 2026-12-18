from dataclasses import dataclass
from urllib.parse import quote

from bs4 import NavigableString, Tag

from websitize.page import Heading, Page, relative_url


def outline(headings: list[Heading]) -> list[Heading]:
    roots: list[Heading] = []
    stack: list[Heading] = []

    for heading in headings:
        node = Heading(
            heading.level,
            heading.title,
            heading.anchor,
        )

        while stack and stack[-1].level >= node.level:
            stack.pop()

        (
            stack[-1].children
            if stack else roots
        ).append(node)

        stack.append(node)

    return roots


@dataclass
class NavigationItem:
    active: bool
    href: str
    label: str
    headings: list[Heading]


def navigation(
    current: Page,
    pages: dict[str, Page],
    entry: str,
) -> list[NavigationItem]:
    items = []

    for page in pages.values():
        active = current.source == page.source
        href = relative_url(
            current.output,
            page.output,
        )

        label = (
            "README"
            if page.source == entry == "README.md"
            else page.title
        )
        headings = page.headings

        if headings and headings[0].level == 1:
            headings = headings[1:]

        items.append(NavigationItem(
            active=active,
            href=href,
            label=label,
            headings=outline(headings),
        ))

    return items


def index_page(page: Page) -> dict:
    url = quote(page.output)
    headings = {
        heading.anchor: heading for heading in page.headings
    }
    sections = []
    heading = page.title
    target = url
    parts = []

    for node in page.body.descendants:
        if isinstance(node, Tag) and node.name in {
            "h1", "h2", "h3",
            "h4", "h5", "h6",
        }:
            if parts or target != url:
                sections.append(
                    {
                        "heading": heading,
                        "url": target,
                        "text": " ".join(parts),
                    }
                )

            current = headings[node["id"]]
            heading = current.title
            target = f"{url}#{quote(current.anchor, safe='')}"
            parts = []

        elif type(node) is NavigableString:
            if node.find_parent([
                "h1", "h2", "h3", "h4", "h5", "h6",
                "script", "style", "template",
            ]):
                continue

            text = " ".join(node.split())

            if text:
                parts.append(text)

    if parts or target != url:
        sections.append({
            "heading": heading, "url": target,
            "text": " ".join(parts),
        })

    return {
        "title": page.title,
        "source": page.source,
        "url": url,
        "sections": sections,
    }
