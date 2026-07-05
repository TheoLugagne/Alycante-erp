"""Addon stylesheet definitions loaded from manifest declarations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from alycante.exceptions import AlycanteError
from alycante.modules.registry import _read_manifest, get_addon_root


@dataclass
class StyleDefinition:
    addon: str
    path: str
    href: str

    def as_dict(self) -> dict[str, str]:
        return {
            "addon": self.addon,
            "path": self.path,
            "href": self.href,
        }


class StyleRegistry:
    def __init__(self) -> None:
        self._styles: list[StyleDefinition] = []

    def register(self, style: StyleDefinition) -> None:
        self._styles.append(style)

    def items(self) -> list[StyleDefinition]:
        return list(self._styles)

    def clear(self) -> None:
        self._styles.clear()

    def as_dicts(self) -> list[dict[str, str]]:
        return [style.as_dict() for style in self.items()]


style_registry = StyleRegistry()


def _load_styles_from_manifest(
    addon_name: str,
    style_paths: list[str],
) -> list[StyleDefinition]:
    styles: list[StyleDefinition] = []
    addon_root = get_addon_root(addon_name)

    for style_ref in style_paths:
        if not isinstance(style_ref, str) or not style_ref.strip():
            raise AlycanteError(
                f"Addon {addon_name!r} manifest 'styles' entries must be non-empty strings."
            )

        relative_path = style_ref.strip()
        style_path = addon_root / relative_path
        if not style_path.is_file():
            raise AlycanteError(
                f"Addon {addon_name!r} manifest styles file not found: {style_path}."
            )

        styles.append(
            StyleDefinition(
                addon=addon_name,
                path=relative_path,
                href=f"{addon_name}/{relative_path}",
            )
        )
    return styles


def load_style_registries(addon_names: list[str]) -> None:
    """Load stylesheet declarations declared in each addon manifest."""
    style_registry.clear()

    for addon_name in addon_names:
        manifest = _read_manifest(addon_name)

        styles_ref = manifest.get("styles", [])
        if styles_ref is None:
            styles_ref = []
        if not isinstance(styles_ref, list):
            raise AlycanteError(f"Addon {addon_name!r} manifest 'styles' must be a list.")

        for style in _load_styles_from_manifest(addon_name, styles_ref):
            style_registry.register(style)


__all__ = [
    "StyleDefinition",
    "StyleRegistry",
    "load_style_registries",
    "style_registry",
]
