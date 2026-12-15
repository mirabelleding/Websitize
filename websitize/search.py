from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

from bs4 import NavigableString, Tag

if TYPE_CHECKING:
    from websitize.document import Document


def index_document(document: Document) -> dict:
    url = quote(document.output)
    headings = {heading.anchor: heading for heading in document.headings}
    sections = []
    heading = document.title
    target = url
    parts = []

    for node in document.body.descendants:
        if isinstance(node, Tag) and node.name in {
            "h1", "h2", "h3", "h4", "h5", "h6",
        }:
            if parts or target != url:
                sections.append({
                    "heading": heading, "url": target,
                    "text": " ".join(parts),
                })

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
        "title": document.title,
        "source": document.source,
        "url": url,
        "sections": sections,
    }
