"""Route registration decorator for addon views."""

from __future__ import annotations

import inspect
from typing import Any, Callable, TypeVar

from alycante.http.registry import RouteDefinition, route_registry

ViewType = TypeVar("ViewType", bound=type[Any])


def route(
    path: str,
    *,
    name: str | None = None,
    module: str | None = None,
    methods: tuple[str, ...] = ("GET",),
) -> Callable[[ViewType], ViewType]:
    """Register a Django REST view on a module HTTP path (under ``/api/``)."""

    def decorator(view_cls: ViewType) -> ViewType:
        route_name = name or view_cls.__name__
        addon_module = module or _guess_addon_module(view_cls)
        route_registry.register(
            RouteDefinition(
                path=path,
                view=view_cls,
                name=route_name,
                module=addon_module,
                methods=methods,
            )
        )
        return view_cls

    return decorator


def _guess_addon_module(view_cls: type[Any]) -> str:
    module = inspect.getmodule(view_cls)
    if module is None:
        return "unknown"
    name = module.__name__
    if name.startswith("alycante.loaded_addons."):
        parts = name.split(".")
        if len(parts) >= 3:
            return parts[2]
    if name.startswith("alycante.addons."):
        parts = name.split(".")
        if len(parts) >= 3:
            return parts[2]
    return "unknown"
