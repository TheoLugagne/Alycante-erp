"""HTML sanitization helpers shared by ORM write paths and frontend policy."""

from __future__ import annotations

import bleach

# Keep in sync with frontend/src/core/fields/richText/sanitizeHtml.ts allowlist.
ALLOWED_TAGS = [
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "p",
    "br",
    "hr",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "del",
    "sub",
    "sup",
    "ul",
    "ol",
    "li",
    "a",
    "blockquote",
    "pre",
    "code",
    "span",
    "div",
    "details",
    "summary",
]

ALLOWED_ATTRIBUTES: dict[str, list[str]] = {
    "a": ["href", "title", "target", "rel", "data-wikilink"],
    "span": ["data-page-mention", "data-wikilink"],
    "div": ["data-embedded-database-id", "data-callout", "contenteditable"],
    "ul": ["data-type"],
    "li": ["data-type", "data-checked"],
    "*": ["class"],
}

ALLOWED_PROTOCOLS = ["http", "https", "mailto", "tel"]


def sanitize_html(value: str) -> str:
    """Return *value* with disallowed tags, attributes, and URL schemes removed."""
    return bleach.clean(
        value,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )


__all__ = [
    "ALLOWED_ATTRIBUTES",
    "ALLOWED_PROTOCOLS",
    "ALLOWED_TAGS",
    "sanitize_html",
]
