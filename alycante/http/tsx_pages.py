"""Extract ``pageDefinition`` exports from addon view TSX files."""

from __future__ import annotations

import json
import re
from typing import Any

from alycante.exceptions import AlycanteError
from alycante.modules.registry import get_addon_root

_PAGE_DEFINITION_PATTERN = re.compile(
    r"export\s+const\s+pageDefinition\s*=\s*(\{)",
    re.MULTILINE,
)


def parse_kanban_config(
    raw: dict[str, Any],
    *,
    page_type: str,
    context: str,
) -> dict[str, Any] | None:
    """Parse and validate the ``kanban`` block from a pageDefinition object."""
    kanban_raw = raw.get("kanban")
    if kanban_raw is None:
        if page_type == "kanban":
            raise AlycanteError(f"{context} type 'kanban' requires a 'kanban' object.")
        return None

    if page_type not in {"list", "kanban"}:
        raise AlycanteError(
            f"{context} defines 'kanban' but page type is {page_type!r}; "
            "kanban config is only allowed for type 'list' or 'kanban'."
        )

    if not isinstance(kanban_raw, dict):
        raise AlycanteError(f"{context} 'kanban' must be an object.")

    group_by = kanban_raw.get("groupBy")
    if not isinstance(group_by, str) or not group_by.strip():
        raise AlycanteError(
            f"{context} kanban.groupBy must be a non-empty string."
        )

    title_field_raw = kanban_raw.get("titleField", "name")
    if not isinstance(title_field_raw, str) or not title_field_raw.strip():
        raise AlycanteError(
            f"{context} kanban.titleField must be a non-empty string when set."
        )

    card_fields_raw = kanban_raw.get("cardFields", [])
    if card_fields_raw is None:
        card_fields_raw = []
    if not isinstance(card_fields_raw, list):
        raise AlycanteError(f"{context} kanban.cardFields must be a list of strings.")

    card_fields: list[str] = []
    for item in card_fields_raw:
        if not isinstance(item, str) or not item.strip():
            raise AlycanteError(
                f"{context} kanban.cardFields entries must be non-empty strings."
            )
        card_fields.append(item.strip())

    group_by_domain = kanban_raw.get("groupByDomain")
    if group_by_domain is not None and not isinstance(group_by_domain, list):
        raise AlycanteError(f"{context} kanban.groupByDomain must be a list when set.")

    payload: dict[str, Any] = {
        "groupBy": group_by.strip(),
        "titleField": title_field_raw.strip(),
        "cardFields": card_fields,
    }
    if group_by_domain is not None:
        payload["groupByDomain"] = group_by_domain
    return payload


def _optional_calendar_field_name(
    calendar_raw: dict[str, Any],
    key: str,
    *,
    context: str,
) -> str | None:
    if key not in calendar_raw or calendar_raw[key] is None:
        return None
    value = calendar_raw[key]
    if not isinstance(value, str) or not value.strip():
        raise AlycanteError(
            f"{context} calendar.{key} must be a non-empty string when set."
        )
    return value.strip()


def parse_calendar_config(
    raw: dict[str, Any],
    *,
    page_type: str,
    context: str,
) -> dict[str, Any] | None:
    """Parse and validate the ``calendar`` block from a pageDefinition object."""
    calendar_raw = raw.get("calendar")
    if calendar_raw is None:
        if page_type == "calendar":
            raise AlycanteError(f"{context} type 'calendar' requires a 'calendar' object.")
        return None

    if page_type not in {"list", "calendar"}:
        raise AlycanteError(
            f"{context} defines 'calendar' but page type is {page_type!r}; "
            "calendar config is only allowed for type 'list' or 'calendar'."
        )

    if not isinstance(calendar_raw, dict):
        raise AlycanteError(f"{context} 'calendar' must be an object.")

    date_start = calendar_raw.get("dateStart")
    if not isinstance(date_start, str) or not date_start.strip():
        raise AlycanteError(
            f"{context} calendar.dateStart must be a non-empty string."
        )

    title_field_raw = calendar_raw.get("titleField", "name")
    if not isinstance(title_field_raw, str) or not title_field_raw.strip():
        raise AlycanteError(
            f"{context} calendar.titleField must be a non-empty string when set."
        )

    payload: dict[str, Any] = {
        "dateStart": date_start.strip(),
        "titleField": title_field_raw.strip(),
    }
    for key in ("dateStop", "colorField", "allDayField"):
        field_name = _optional_calendar_field_name(calendar_raw, key, context=context)
        if field_name is not None:
            payload[key] = field_name
    return payload


def _extract_braced_object(source: str, start: int) -> str:
    """Return a balanced ``{ ... }`` substring starting at *start*."""
    if start >= len(source) or source[start] != "{":
        raise AlycanteError("Expected object literal to start with '{'.")

    depth = 0
    index = start
    in_string: str | None = None
    escaped = False

    while index < len(source):
        char = source[index]
        if in_string is not None:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == in_string:
                in_string = None
        elif char in {"'", '"'}:
            in_string = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
        index += 1

    raise AlycanteError("Unterminated object literal in pageDefinition export.")


def _strip_type_suffix(source: str) -> str:
    """Remove trailing ``as const`` / ``satisfies`` annotations."""
    return re.split(r"\s+as\s+const\b|\s+satisfies\b", source, maxsplit=1)[0].strip()


def _js_object_literal_to_json(object_literal: str) -> str:
    """Best-effort conversion of a simple JS object literal to JSON."""
    text = _strip_type_suffix(object_literal)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"//.*?$", "", text, flags=re.MULTILINE)
    text = re.sub(r"'([^'\\]*(?:\\.[^'\\]*)*)'", r'"\1"', text)
    text = re.sub(r"(\{|,)\s*([A-Za-z_][\w]*)\s*:", r'\1"\2":', text)
    text = re.sub(r",\s*}", "}", text)
    text = re.sub(r",\s*]", "]", text)
    return text


def _parse_page_definition_object(object_literal: str, *, context: str) -> dict[str, Any]:
    try:
        payload = json.loads(_js_object_literal_to_json(object_literal))
    except json.JSONDecodeError as exc:
        raise AlycanteError(f"{context}: invalid pageDefinition object: {exc}") from exc

    if not isinstance(payload, dict):
        raise AlycanteError(f"{context}: pageDefinition must be an object.")
    return payload


def extract_page_definition(source: str, *, context: str) -> dict[str, Any] | None:
    """Return the parsed ``pageDefinition`` object from TSX source, if present."""
    match = _PAGE_DEFINITION_PATTERN.search(source)
    if match is None:
        return None

    object_literal = _extract_braced_object(source, match.start(1))
    return _parse_page_definition_object(object_literal, context=context)


def load_page_definitions_from_manifest(
    addon_name: str,
    page_paths: list[str],
) -> list[tuple[str, dict[str, Any]]]:
    """Load ``(component_name, raw_definition)`` pairs from manifest-listed TSX files."""
    if not isinstance(page_paths, list):
        raise AlycanteError(
            f"Addon {addon_name!r} manifest 'pages' must be a list of TSX paths."
        )

    addon_root = get_addon_root(addon_name)
    pages: list[tuple[str, dict[str, Any]]] = []
    for relative_path in page_paths:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise AlycanteError(
                f"Addon {addon_name!r} manifest 'pages' entries must be non-empty strings."
            )

        file_path = addon_root / relative_path.strip()
        if not file_path.is_file():
            raise AlycanteError(
                f"Addon {addon_name!r} manifest page {relative_path!r} not found: {file_path}."
            )

        source = file_path.read_text(encoding="utf-8")
        raw = extract_page_definition(source, context=str(file_path))
        if raw is None:
            raise AlycanteError(
                f"{file_path} is declared in the manifest but does not export pageDefinition."
            )
        pages.append((file_path.stem, raw))
    return pages


__all__ = [
    "extract_page_definition",
    "load_page_definitions_from_manifest",
    "parse_calendar_config",
    "parse_kanban_config",
]
