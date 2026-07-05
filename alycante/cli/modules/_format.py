"""Terminal and JSON formatting for module catalog output."""

from __future__ import annotations

import json
from typing import Any


def format_version(entry: dict[str, Any]) -> str:
    available = entry.get("version")
    installed = entry.get("installed_version")
    if (
        entry.get("state") == "installed"
        and isinstance(installed, str)
        and isinstance(available, str)
        and installed != available
    ):
        return f"{installed} → {available}"
    if isinstance(available, str):
        return available
    if isinstance(installed, str):
        return installed
    return "—"


def print_catalog(entries: list[dict[str, Any]], *, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(entries, indent=2, sort_keys=True))
        return

    headers = ("SLUG", "NAME", "VERSION", "STATE", "DEPENDS")
    rows: list[tuple[str, ...]] = []
    for entry in entries:
        depends = entry.get("depends") or []
        depends_text = ", ".join(depends) if isinstance(depends, list) else ""
        rows.append(
            (
                str(entry.get("slug", "")),
                str(entry.get("name", "")),
                format_version(entry),
                str(entry.get("state", "")),
                depends_text,
            )
        )

    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    line = "  ".join(header.ljust(widths[index]) for index, header in enumerate(headers))
    print(line)
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)))


def print_entry(entry: dict[str, Any], *, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(entry, indent=2, sort_keys=True))
        return

    print(f"slug:      {entry.get('slug')}")
    print(f"name:      {entry.get('name')}")
    print(f"version:   {format_version(entry)}")
    print(f"state:     {entry.get('state')}")
    print(f"enabled:   {entry.get('is_enabled')}")
    print(f"discoverable: {entry.get('discoverable')}")
    depends = entry.get("depends") or []
    if isinstance(depends, list) and depends:
        print(f"depends:   {', '.join(depends)}")
