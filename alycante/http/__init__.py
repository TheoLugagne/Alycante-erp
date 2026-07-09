"""HTTP layer helpers (routing, menus, base views)."""

from alycante.http.menu import MenuDefinition, menu_registry, register_menu
from alycante.http.pages import (
    PageDefinition,
    PageExtensionDefinition,
    ViewMenuDefinition,
    load_view_registries,
    merge_db_pages,
    page_extension_registry,
    page_registry,
    view_menu_registry,
)
from alycante.http.styles import StyleDefinition, load_style_registries, style_registry
from alycante.http.registry import RouteDefinition, route_registry
from alycante.http.routing import route


def bind_pages_and_menus(*args, **kwargs):
    """Lazy wrapper so importing ``alycante.http`` does not require Django."""
    from alycante.http.binding import bind_pages_and_menus as _bind

    return _bind(*args, **kwargs)


__all__ = [
    "MenuDefinition",
    "PageDefinition",
    "PageExtensionDefinition",
    "RouteDefinition",
    "StyleDefinition",
    "ViewMenuDefinition",
    "bind_pages_and_menus",
    "load_style_registries",
    "load_view_registries",
    "merge_db_pages",
    "menu_registry",
    "page_extension_registry",
    "page_registry",
    "register_menu",
    "route",
    "route_registry",
    "style_registry",
    "view_menu_registry",
]
