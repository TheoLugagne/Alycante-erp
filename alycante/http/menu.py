"""Menu definitions registered by addons."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from alycante.exceptions import AlycanteError
from alycante.i18n import _
from alycante.http.registry import route_registry


@dataclass
class MenuDefinition:
    entry_id: str
    name: str
    module: str
    parent_id: str | None = None
    route_name: str | None = None
    page_id: str | None = None
    frontend_path: str | None = None
    api_route: str | None = None
    sequence: int = 10


class MenuRegistry:
    def __init__(self) -> None:
        self._entries: list[MenuDefinition] = []
        self._by_id: dict[str, MenuDefinition] = {}

    def register(self, entry: MenuDefinition) -> None:
        if entry.entry_id in self._by_id:
            raise AlycanteError(f"Menu entry {entry.entry_id!r} is already registered.")
        self._entries.append(entry)
        self._by_id[entry.entry_id] = entry

    def items(self) -> list[MenuDefinition]:
        return sorted(self._entries, key=lambda item: (item.sequence, item.entry_id))

    def clear(self) -> None:
        self._entries.clear()
        self._by_id.clear()

    def unregister_module(self, module: str) -> None:
        self._entries = [entry for entry in self._entries if entry.module != module]
        self._by_id = {
            entry_id: entry
            for entry_id, entry in self._by_id.items()
            if entry.module != module
        }

    def _resolve_api_route(self, entry: MenuDefinition) -> str | None:
        if entry.api_route is not None:
            return entry.api_route
        if entry.route_name:
            route = route_registry.get(entry.route_name)
            return f"/api/{route.path}"
        return None

    def _entry_to_tree_node(self, entry: MenuDefinition) -> dict[str, Any]:
        node: dict[str, Any] = {
            "entry_id": entry.entry_id,
            "name": _(entry.name),
        }
        if entry.page_id is not None:
            node["page_id"] = entry.page_id
            if entry.frontend_path is not None:
                node["frontend_path"] = entry.frontend_path
            api_route = self._resolve_api_route(entry)
            if api_route is not None:
                node["api_route"] = api_route
        return node

    def as_tree(self) -> list[dict[str, Any]]:
        children_by_parent: dict[str | None, list[MenuDefinition]] = {}
        for entry in self.items():
            children_by_parent.setdefault(entry.parent_id, []).append(entry)

        def build_subtree(parent_id: str | None) -> list[dict[str, Any]]:
            nodes: list[dict[str, Any]] = []
            for entry in children_by_parent.get(parent_id, []):
                node = self._entry_to_tree_node(entry)
                node["children"] = build_subtree(entry.entry_id)
                nodes.append(node)
            return nodes

        return build_subtree(None)

    def as_dicts(self) -> list[dict[str, str | int | None]]:
        items: list[dict[str, str | int | None]] = []
        for entry in self.items():
            route_path = self._resolve_api_route(entry)
            items.append(
                {
                    "entry_id": entry.entry_id,
                    "name": _(entry.name),
                    "module": entry.module,
                    "parent_id": entry.parent_id,
                    "route_name": entry.route_name,
                    "route": route_path,
                    "page_id": entry.page_id,
                    "frontend_path": entry.frontend_path,
                    "api_route": entry.api_route,
                    "sequence": entry.sequence,
                }
            )
        return items


menu_registry = MenuRegistry()


def register_menu(
    entry_id: str,
    name: str,
    *,
    module: str,
    parent_id: str | None = None,
    route_name: str | None = None,
    page_id: str | None = None,
    frontend_path: str | None = None,
    api_route: str | None = None,
    sequence: int = 10,
) -> None:
    menu_registry.register(
        MenuDefinition(
            entry_id=entry_id,
            name=name,
            module=module,
            parent_id=parent_id,
            route_name=route_name,
            page_id=page_id,
            frontend_path=frontend_path,
            api_route=api_route,
            sequence=sequence,
        )
    )
