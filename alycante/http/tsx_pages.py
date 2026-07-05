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
]
