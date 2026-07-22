"""Tests for incremental page/menu refresh during module upgrade."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from alycante.exceptions import AlycanteError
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


def test_load_extension_only_addon_attaches_to_existing_parent_pages() -> None:
    page_registry.clear()
    from alycante.http.pages import page_extension_registry

    page_extension_registry.clear()
    load_view_registries(["core", "project", "workspace"])

    project_form = page_registry.get("project.project.form")
    assert "workspace_ids" not in project_form.fields

    load_addon_into_view_registries("project_workspace")

    project_form = page_registry.get("project.project.form")
    workspace_form = page_registry.get("workspace.workspace.form")
    assert "workspace_ids" in project_form.fields
    assert "project_id" in workspace_form.fields
    assert page_extension_registry.get("project_workspace.project.form")


def test_refresh_extension_only_addon_can_be_reloaded() -> None:
    page_registry.clear()
    from alycante.http.pages import page_extension_registry

    page_extension_registry.clear()
    load_view_registries(["core", "project", "workspace", "project_workspace"])
    unregister_addon_from_view_registries("project_workspace")

    project_form = page_registry.get("project.project.form")
    assert not any(
        extension.addon == "project_workspace" for extension in project_form.extensions
    )
    with pytest.raises(AlycanteError):
        page_extension_registry.get("project_workspace.project.form")

    load_addon_into_view_registries("project_workspace")

    project_form = page_registry.get("project.project.form")
    assert page_extension_registry.get("project_workspace.project.form")
    assert any(
        extension.addon == "project_workspace" for extension in project_form.extensions
    )


def test_url_resolver_sees_in_place_urlpattern_updates() -> None:
    """Included URLconfs cache ``url_patterns``; refresh must mutate that list."""
    from django.http import HttpRequest, HttpResponse
    from django.urls import clear_url_caches, path
    from django.urls.resolvers import RegexPattern, URLResolver

    def view_a(_request: HttpRequest) -> HttpResponse:
        return HttpResponse("a")

    def view_b(_request: HttpRequest) -> HttpResponse:
        return HttpResponse("b")

    patterns = [path("a/", view_a, name="a")]
    resolver = URLResolver(RegexPattern(r"^/"), patterns)
    _ = resolver.url_patterns

    patterns.clear()
    patterns.extend(
        [
            path("a/", view_a, name="a"),
            path("b/", view_b, name="b"),
        ]
    )
    clear_url_caches()

    assert resolver.resolve("/b/").url_name == "b"
