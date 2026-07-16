"""Tests for incremental page/menu refresh during module upgrade."""

from __future__ import annotations

from unittest.mock import patch

from alycante.http.binding import (
    _bind_routes_for_addon,
    refresh_addon_pages_and_menus,
)
from alycante.http.pages import (
    load_addon_into_view_registries,
    load_view_registries,
    page_registry,
    unregister_addon_from_view_registries,
)
from alycante.http.registry import RouteDefinition, route_registry
from alycante.http.views import PublicAPIView


def _controller_route() -> RouteDefinition:
    class DummyUpgradeView(PublicAPIView):
        pass

    return RouteDefinition(
        path="modules/<slug:slug>/upgrade/",
        view=DummyUpgradeView,
        name="core.modules.api.upgrade",
        module="core",
        methods=("POST",),
    )


def test_load_addon_into_view_registries_after_bootstrap_does_not_duplicate() -> None:
    page_registry.clear()
    load_view_registries(["core"])
    unregister_addon_from_view_registries("core")
    load_addon_into_view_registries("core")
    assert page_registry.get("core.users.list").addon == "core"


def test_refresh_addon_pages_and_menus_keeps_controller_routes() -> None:
    page_registry.clear()
    route_registry.clear()
    route_registry.register(_controller_route())
    load_view_registries(["core"])
    _bind_routes_for_addon("core")

    with patch("alycante.http.binding._refresh_django_urls"):
        refresh_addon_pages_and_menus("core")

    route_registry.get("core.modules.api.upgrade")
    assert page_registry.get("core.users.list").addon == "core"


def test_bind_routes_for_addon_replaces_only_model_routes() -> None:
    page_registry.clear()
    route_registry.clear()
    route_registry.register(_controller_route())
    load_view_registries(["core"])
    _bind_routes_for_addon("core")
    initial_model_routes = sorted(
        route.name
        for route in route_registry.items()
        if route.module == "core" and route.name != "core.modules.api.upgrade"
    )
    assert initial_model_routes

    _bind_routes_for_addon("core")

    route_registry.get("core.modules.api.upgrade")
    rebound_model_routes = sorted(
        route.name
        for route in route_registry.items()
        if route.module == "core" and route.name != "core.modules.api.upgrade"
    )
    assert rebound_model_routes == initial_model_routes
