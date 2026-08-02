"""Parse wikilinks and page mentions from document content."""

from __future__ import annotations

import html
import re
from typing import Any

WIKILINK_PATTERN = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
PAGE_MENTION_PATTERN = re.compile(r"@([^\s@][^\s@]*)")
HTML_WIKILINK_ATTR_PATTERN = re.compile(
    r'<[^>]+\sdata-wikilink\s*=\s*("([^"]*)"|\'([^\']*)\')[^>]*>',
    re.IGNORECASE,
)
HTML_MENTION_ATTR_PATTERN = re.compile(
    r'<[^>]+\sdata-page-mention\s*=\s*("([^"]*)"|\'([^\']*)\')[^>]*>',
    re.IGNORECASE,
)


def _decode_html_entities(value: str) -> str:
    return html.unescape(value)


def extract_wikilinks_from_markdown(content: str) -> list[str]:
    names: list[str] = []
    for match in WIKILINK_PATTERN.finditer(content):
        page_name = match.group(1).strip()
        if page_name:
            names.append(page_name)
    return names


def extract_page_mentions_from_markdown(content: str) -> list[str]:
    names: list[str] = []
    for match in PAGE_MENTION_PATTERN.finditer(content):
        page_name = match.group(1).strip()
        if page_name:
            names.append(page_name)
    return names


def _extract_names_from_html_attribute(content: str, pattern: re.Pattern[str]) -> list[str]:
    names: list[str] = []
    for match in pattern.finditer(content):
        page_name = _decode_html_entities(match.group(2) or match.group(3) or "").strip()
        if page_name:
            names.append(page_name)
    return names


def _extract_from_html_text_content(content: str) -> tuple[list[str], list[str]]:
    """Extract wiki syntax from visible text nodes inside HTML."""
    text = re.sub(r"<[^>]+>", " ", content)
    text = html.unescape(text)
    return (
        extract_wikilinks_from_markdown(text),
        extract_page_mentions_from_markdown(text),
    )


def extract_linked_page_names(content: str, content_type: str) -> list[str]:
    names: set[str] = set()

    if content_type == "markdown":
        names.update(extract_wikilinks_from_markdown(content))
        names.update(extract_page_mentions_from_markdown(content))
    elif content_type == "html":
        names.update(_extract_names_from_html_attribute(content, HTML_WIKILINK_ATTR_PATTERN))
        names.update(_extract_names_from_html_attribute(content, HTML_MENTION_ATTR_PATTERN))
        plain_wikilinks, plain_mentions = _extract_from_html_text_content(content)
        names.update(plain_wikilinks)
        names.update(plain_mentions)

    return sorted(names)


def resolve_page_name_to_id(
    page_name: str,
    pages: list[dict[str, Any]],
) -> int | None:
    normalized = page_name.strip().lower()
    for page in pages:
        name = str(page.get("name") or "").strip().lower()
        if name == normalized:
            return int(page["id"])
    return None


def _content_for_type(row: dict[str, Any], content_type: str) -> str:
    if content_type == "html":
        return str(row.get("content_html") or "")
    if content_type == "text":
        return str(row.get("content_text") or "")
    return str(row.get("content_markdown") or "")


def sync_document_links(env: Any, document_id: int) -> None:
    """Upsert outgoing workspace links for a document based on its content."""
    Document = env["document.document"]
    Link = env["workspace.link"]

    document = Document.browse(document_id).exists()
    if not document:
        return

    rows = document.read(
        [
            "content_type",
            "content_html",
            "content_markdown",
            "content_text",
            "workspace_id",
        ]
    )
    row = rows[0]
    workspace_id = row.get("workspace_id")

    existing = Link.search([("source_id", "=", int(document_id))])
    if workspace_id is None:
        if existing:
            existing.unlink()
        return

    content_type = str(row.get("content_type") or "markdown")
    content = _content_for_type(row, content_type)
    page_rows = Document.search([("workspace_id", "=", int(workspace_id))]).read(["id", "name"])

    linked_names = extract_linked_page_names(content, content_type)
    target_ids: set[int] = set()
    for page_name in linked_names:
        target_id = resolve_page_name_to_id(page_name, page_rows)
        if target_id is not None and target_id != int(document_id):
            target_ids.add(target_id)

    existing_rows = existing.read(["id", "target_id"])
    existing_by_target = {int(item["target_id"]): int(item["id"]) for item in existing_rows}

    for target_id, link_id in existing_by_target.items():
        if target_id not in target_ids:
            Link.browse(link_id).unlink()

    for target_id in target_ids:
        if target_id not in existing_by_target:
            Link.create(
                {
                    "source_id": int(document_id),
                    "target_id": target_id,
                    "link_type": "wikilink",
                }
            )
