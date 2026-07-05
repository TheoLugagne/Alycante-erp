"""In-memory registries for module routes and menus."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from alycante.exceptions import AlycanteError


@dataclass
class RouteDefinition:
    path: str
    view: type[Any]
    name: str
    module: str
    methods: tuple[str, ...] = ("GET",)


class RouteRegistry:
    def __init__(self) -> None:
        self._routes: list[RouteDefinition] = []
        self._by_name: dict[str, RouteDefinition] = {}

    def register(self, route: RouteDefinition) -> None:
        path = route.path.lstrip("/")
        if path and not path.endswith("/"):
            path = f"{path}/"
        route = RouteDefinition(
            path=path,
            view=route.view,
            name=route.name,
            module=route.module,
            methods=route.methods,
        )
        if route.name in self._by_name:
            raise AlycanteError(f"Route name {route.name!r} is already registered.")
        self._routes.append(route)
        self._by_name[route.name] = route

    def get(self, name: str) -> RouteDefinition:
        try:
            return self._by_name[name]
        except KeyError as exc:
            raise AlycanteError(f"Route {name!r} is not registered.") from exc

    def items(self) -> list[RouteDefinition]:
        return list(self._routes)

    def clear(self) -> None:
        self._routes.clear()
        self._by_name.clear()

    def unregister_module(self, module: str) -> None:
        """Remove all routes registered for *module* (addon slug)."""
        names_to_remove = [
            route.name for route in self._routes if route.module == module
        ]
        if not names_to_remove:
            return
        self._routes = [route for route in self._routes if route.module != module]
        for name in names_to_remove:
            del self._by_name[name]

    def as_django_urls(self) -> list[Any]:
        from django.urls import path

        return [
            path(route.path, route.view.as_view(), name=route.name)
            for route in self._routes
        ]


route_registry = RouteRegistry()
