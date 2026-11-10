"""Bind page declarations from view registries to HTTP routes and menus."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from alycante.exceptions import AlycanteError
from alycante.http.menu import MenuDefinition, menu_registry
from alycante.http.pages import (
    COLLECTION_PAGE_TYPES,
    MODEL_PAGE_TYPES,
    PageDefinition,
    load_addon_into_view_registries,
    load_view_registries,
    page_registry,
    unregister_addon_from_view_registries,
    view_menu_registry,
)
from alycante.http.registry import RouteDefinition, route_registry
from alycante.http.views import ModelDetailView, ModelListCreateView, ModelUnlinkView

if TYPE_CHECKING:
    from alycante.orm.environments import Environment

_LIST_METHODS = ("GET", "POST")
_DETAIL_METHODS = ("GET", "PATCH", "DELETE")


def _safe_class_name(page_id: str) -> str:
    return page_id.replace(".", "_").replace("-", "_")


def _django_path(api_route: str) -> str:
    """Convert a registry ``api_route`` (``/api/...``) to a Django URL path."""
    path = api_route.strip()
    if not path.startswith("/"):
        path = f"/{path}"
    if path.startswith("/api/"):
        path = path[5:]
    elif path.startswith("/"):
        path = path[1:]
    path = path.replace("<id>", "<int:record_id>")
    return path.lstrip("/")


def _normalize_route_path(path: str) -> str:
    normalized = path.strip().lstrip("/")
    if normalized and not normalized.endswith("/"):
        normalized = f"{normalized}/"
    return normalized


def _route_path_is_registered(api_route: str) -> bool:
    """Return whether a controller already registered *api_route*."""
    target = _normalize_route_path(_django_path(api_route))
    for route in route_registry.items():
        if _normalize_route_path(route.path) == target:
            return True
    return False


def _has_list_page_for_route(page: PageDefinition) -> bool:
    if not page.api_route:
        return False
    for other in page_registry.items():
        if other.page_id == page.page_id:
            continue
        if other.type == "list" and other.api_route == page.api_route:
            return True
    return False


def _search_filters_for_page(page: PageDefinition) -> dict[str, tuple[str, str]]:
    """Search fields plus calendar dates, so a window domain can use ``>=`` / ``<=``.

    Date names are omitted from ``page.search``, so the list search bar does not
    grow a date row. Once a name is a search filter, any domain operator is
    accepted.
    """
    filters = {
        param: (param, operator) for param, operator in page.search.items()
    }
    calendar = page.calendar or {}
    for key in ("dateStart", "dateStop"):
        name = calendar.get(key)
        if isinstance(name, str) and name.strip() and name not in filters:
            filters[name] = (name, "<=")
    return filters


def _create_list_view(page: PageDefinition) -> type[ModelListCreateView]:
    attrs: dict[str, Any] = {
        "model_name": page.model,
        "__module__": __name__,
    }
    if page.fields:
        attrs["fields"] = list(page.fields)
    filters = _search_filters_for_page(page)
    if filters:
        attrs["search_filters"] = filters
    name = f"BoundListView_{_safe_class_name(page.page_id)}"
    attrs["__qualname__"] = name
    return type(name, (ModelListCreateView,), attrs)


def _create_detail_view(page: PageDefinition) -> type[ModelDetailView]:
    attrs: dict[str, Any] = {
        "model_name": page.model,
        "__module__": __name__,
    }
    if page.fields:
        attrs["fields"] = list(page.fields)
    name = f"BoundDetailView_{_safe_class_name(page.page_id)}"
    attrs["__qualname__"] = name
    return type(name, (ModelDetailView,), attrs)


def _create_unlink_view(page: PageDefinition) -> type[ModelUnlinkView]:
    attrs: dict[str, Any] = {
        "model_name": page.model,
        "__module__": __name__,
    }
    name = f"BoundUnlinkView_{_safe_class_name(page.page_id)}"
    attrs["__qualname__"] = name
    return type(name, (ModelUnlinkView,), attrs)


def _unlink_api_route(page: PageDefinition) -> str:
    if not page.api_prefix:
        raise AlycanteError(
            f"Page {page.page_id!r} with model {page.model!r} has no api_prefix."
        )
    return f"/api/{page.api_prefix}/unlink/"


def _register_unlink_route(page: PageDefinition) -> None:
    if page.type != "list" or not page.model:
        return

    view_cls = _create_unlink_view(page)
    route_registry.register(
        RouteDefinition(
            path=_django_path(_unlink_api_route(page)),
            view=view_cls,
            name=f"{page.page_id}.unlink",
            module=page.addon,
            methods=("POST",),
        )
    )


def _register_model_page_route(
    page: PageDefinition,
    *,
    methods: tuple[str, ...],
) -> None:
    if (
        page.type in COLLECTION_PAGE_TYPES
        and page.type != "list"
        and _has_list_page_for_route(page)
    ):
        return

    if not page.api_route:
        raise AlycanteError(
            f"Page {page.page_id!r} with model {page.model!r} has no api_route."
        )

    if _route_path_is_registered(page.api_route):
        return

    if page.type in COLLECTION_PAGE_TYPES:
        view_cls = _create_list_view(page)
    elif page.type == "form":
        view_cls = _create_detail_view(page)
    else:
        raise AlycanteError(
            f"Page {page.page_id!r} has unsupported model page type {page.type!r}."
        )

    route_registry.register(
        RouteDefinition(
            path=_django_path(page.api_route),
            view=view_cls,
            name=page.page_id,
            module=page.addon,
            methods=methods,
        )
    )
    if page.type == "list":
        _register_unlink_route(page)


def _unregister_bound_model_routes_for_addon(addon_name: str) -> None:
    """Remove auto-bound CRUD routes for *addon_name*, keeping controller routes."""
    remaining = [
        route
        for route in route_registry.items()
        if not (route.module == addon_name and _is_bound_model_route(route))
    ]
    route_registry.clear()
    for route in remaining:
        route_registry.register(route)


def _bind_routes_for_addon(addon_name: str) -> None:
    _unregister_bound_model_routes_for_addon(addon_name)
    for page in page_registry.items():
        if page.addon != addon_name or not page.model or page.type not in MODEL_PAGE_TYPES:
            continue
        if page.type in COLLECTION_PAGE_TYPES:
            _register_model_page_route(page, methods=_LIST_METHODS)
        else:
            _register_model_page_route(page, methods=_DETAIL_METHODS)


def _bind_menus_for_addon(addon_name: str, *, env: Environment | None = None) -> None:
    menu_registry.unregister_module(addon_name)
    for entry in view_menu_registry.items():
        if entry.addon != addon_name:
            continue
        route_name = None
        page_id = None
        frontend_path = None
        api_route = None
        if entry.page is not None:
            page = page_registry.get(entry.page)
            page_id = page.page_id
            frontend_path = _resolve_frontend_path(page, env=env)
            api_route = page.api_route
            route_name = _route_name_for_page(page)

        menu_registry.register(
            MenuDefinition(
                entry_id=entry.entry_id,
                name=entry.name,
                module=entry.addon,
                parent_id=entry.parent_id,
                route_name=route_name,
                page_id=page_id,
                frontend_path=frontend_path,
                api_route=api_route,
                sequence=entry.sequence,
            )
        )


def _bind_crud_routes() -> None:
    for page in page_registry.items():
        if not page.model or page.type not in MODEL_PAGE_TYPES:
            continue
        if page.type in COLLECTION_PAGE_TYPES:
            _register_model_page_route(page, methods=_LIST_METHODS)
        else:
            _register_model_page_route(page, methods=_DETAIL_METHODS)


def _route_name_for_page(page: PageDefinition) -> str | None:
    if not page.model or page.type not in MODEL_PAGE_TYPES or not page.api_route:
        return None
    return page.page_id


def _resolve_frontend_path(
    page: PageDefinition,
    *,
    env: Environment | None = None,
) -> str:
    path = page.path
    if page.page_id != "core.parameters" or ":id" not in path or env is None:
        return path
    if "core.parameters" not in env.registry:
        return path
    record = env["core.parameters"].search([], limit=1)
    if not record:
        return path
    return path.replace(":id", str(record.id))


def _bind_menus(*, env: Environment | None = None) -> None:
    for entry in view_menu_registry.items():
        route_name = None
        page_id = None
        frontend_path = None
        api_route = None
        if entry.page is not None:
            page = page_registry.get(entry.page)
            page_id = page.page_id
            frontend_path = _resolve_frontend_path(page, env=env)
            api_route = page.api_route
            route_name = _route_name_for_page(page)

        menu_registry.register(
            MenuDefinition(
                entry_id=entry.entry_id,
                name=entry.name,
                module=entry.addon,
                parent_id=entry.parent_id,
                route_name=route_name,
                page_id=page_id,
                frontend_path=frontend_path,
                api_route=api_route,
                sequence=entry.sequence,
            )
        )


def _is_bound_model_route(route: RouteDefinition) -> bool:
    view = route.view
    if not isinstance(view, type):
        return False
    if view.__module__ != __name__:
        return False
    return (
        issubclass(view, ModelListCreateView)
        or issubclass(view, ModelDetailView)
        or issubclass(view, ModelUnlinkView)
    )


def bind_pages_and_menus(
    addon_names: list[str] | None = None,
    *,
    env: Environment | None = None,
    overlay_db: bool = False,
) -> None:
    """Bind CRUD routes and menu entries from loaded view registries.

    When *addon_names* is provided, ``load_view_registries`` is called first.
    Otherwise ``page_registry`` and ``view_menu_registry`` must already be
    populated (for example after a prior ``load_view_registries`` call).
    """
    if addon_names is not None:
        load_view_registries(addon_names, env=env, overlay_db=overlay_db)
    _bind_crud_routes()
    _bind_menus(env=env)


def rebind_pages_and_menus(
    addon_names: list[str],
    *,
    env: Environment | None = None,
) -> None:
    """Replace model CRUD routes and menus for *addon_names*, keeping controllers."""
    static_routes = [
        route for route in route_registry.items() if not _is_bound_model_route(route)
    ]
    route_registry.clear()
    for route in static_routes:
        route_registry.register(route)

    menu_registry.clear()
    bind_pages_and_menus(addon_names, env=env, overlay_db=True)


def _refresh_django_urls() -> None:
    try:
        from api.urls import refresh_urlpatterns
    except ImportError:
        return
    refresh_urlpatterns()


def refresh_addon_pages_and_menus(
    addon_name: str,
    *,
    env: Environment | None = None,
) -> None:
    """Incrementally (re)register routes and menus for one addon."""
    unregister_addon_from_view_registries(addon_name)
    _unregister_bound_model_routes_for_addon(addon_name)
    menu_registry.unregister_module(addon_name)

    load_addon_into_view_registries(addon_name, env=env, overlay_db=True)
    _bind_routes_for_addon(addon_name)
    _bind_menus_for_addon(addon_name, env=env)
    _refresh_django_urls()


def unregister_addon_views(addon_name: str) -> None:
    """Incrementally remove routes and menus for one addon."""
    unregister_addon_from_view_registries(addon_name)
    route_registry.unregister_module(addon_name)
    menu_registry.unregister_module(addon_name)
    _refresh_django_urls()


__all__ = [
    "bind_pages_and_menus",
    "rebind_pages_and_menus",
    "refresh_addon_pages_and_menus",
    "unregister_addon_views",
]
