"""Tests for page field filtering that keeps x2many and field spec widgets."""

from __future__ import annotations

from unittest.mock import MagicMock

from alycante.http.metadata import resolve_page_field_names
from alycante.http.pages import (
    PageDefinition,
    _apply_filtered_page_fields,
    load_addon_into_view_registries,
    page_extension_registry,
    page_registry,
    view_menu_registry,
)
from alycante.modules.registry import load_addons
from alycante.orm.environments import Environment


def test_resolve_page_field_names_includes_stored_x2many() -> None:
    registry = load_addons(["core"])
    model_cls = registry["core.groups"]

    resolved = resolve_page_field_names(
        model_cls,
        ["name", "description", "users", "model_access"],
    )

    assert resolved == ["name", "description", "users", "model_access"]


def test_groups_list_page_keeps_x2many_fields_after_registry_load() -> None:
    registry = load_addons(["core"])
    env = MagicMock(spec=Environment)
    env.registry = registry

    page_registry.clear()
    page_extension_registry.clear()
    view_menu_registry.clear()
    load_addon_into_view_registries("core", env=env)

    page = page_registry.get("core.groups.list")

    assert page.fields == ["name", "description", "users", "model_access"]


def test_groups_list_page_field_specs_after_registry_load() -> None:
    registry = load_addons(["core"])
    env = MagicMock(spec=Environment)
    env.registry = registry

    page_registry.clear()
    page_extension_registry.clear()
    view_menu_registry.clear()
    load_addon_into_view_registries("core", env=env)

    page = page_registry.get("core.groups.list")

    assert page.field_specs == [
        {"name": "name"},
        {"name": "description"},
        {"name": "users"},
        {"name": "model_access"},
    ]


def test_groups_form_page_field_specs_after_registry_load() -> None:
    registry = load_addons(["core"])
    env = MagicMock(spec=Environment)
    env.registry = registry

    page_registry.clear()
    page_extension_registry.clear()
    view_menu_registry.clear()
    load_addon_into_view_registries("core", env=env)

    page = page_registry.get("core.groups.form")

    assert page.field_specs == [
        {"name": "name"},
        {"name": "description"},
        {"name": "users", "widget": "many2many_badge", "options": {"edit": "link"}},
        {"name": "model_access", "widget": "one2many_list", "options": {"edit": "full"}},
    ]


def test_apply_filtered_page_fields_preserves_field_specs_widgets() -> None:
    registry = load_addons(["core"])
    env = MagicMock(spec=Environment)
    env.registry = registry

    page = PageDefinition(
        page_id="test.groups",
        addon="test",
        type="list",
        path="/groups",
        model="core.groups",
        fields=["name", "users", "model_access"],
        field_specs=[
            {"name": "name"},
            {"name": "users", "widget": "many2many_badge"},
            {"name": "model_access", "widget": "one2many_list"},
        ],
    )

    _apply_filtered_page_fields(env, page)

    assert page.fields == ["name", "users", "model_access"]
    assert page.field_specs == [
        {"name": "name"},
        {"name": "users", "widget": "many2many_badge"},
        {"name": "model_access", "widget": "one2many_list"},
    ]
