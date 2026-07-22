"""Tests for kanban page type parsing, routing, and validation."""

from __future__ import annotations

import pytest

from alycante.exceptions import AlycanteError
from alycante.http.binding import _has_list_page_for_route
from alycante.http.pages import (
    PageDefinition,
    PageRegistry,
    _build_page_definition,
    api_route_for_page,
    page_registry,
)
from alycante.http.tsx_pages import parse_kanban_config


def _kanban_page_raw(**overrides: object) -> dict[str, object]:
    raw: dict[str, object] = {
        "id": "document.document.kanban",
        "type": "kanban",
        "path": "/document/documents/kanban",
        "model": "document.document",
        "fields": ["name", "content_type"],
        "kanban": {
            "groupBy": "content_type",
            "titleField": "name",
            "cardFields": [],
        },
    }
    raw.update(overrides)
    return raw


def test_api_route_for_page_kanban_uses_collection_route() -> None:
    assert api_route_for_page("kanban", "document/documents") == "/api/document/documents/"


def test_parse_kanban_config_requires_group_by() -> None:
    with pytest.raises(AlycanteError, match="kanban.groupBy"):
        parse_kanban_config(
            {"kanban": {"titleField": "name"}},
            page_type="kanban",
            context="test",
        )


def test_parse_kanban_config_allows_kanban_on_list_page() -> None:
    parsed = parse_kanban_config(
        {"kanban": {"groupBy": "status_id", "titleField": "name", "cardFields": []}},
        page_type="list",
        context="test",
    )
    assert parsed == {
        "groupBy": "status_id",
        "titleField": "name",
        "cardFields": [],
    }


def test_build_page_definition_parses_list_page_with_kanban() -> None:
    page = _build_page_definition(
        "project",
        {
            "id": "project.task.list",
            "type": "list",
            "path": "/project/tasks",
            "model": "project.task",
            "fields": ["name", "status_id"],
            "kanban": {
                "groupBy": "status_id",
                "titleField": "name",
                "cardFields": ["priority"],
            },
        },
        context="Addon project",
    )

    assert page.type == "list"
    assert page.kanban == {
        "groupBy": "status_id",
        "titleField": "name",
        "cardFields": ["priority"],
    }


def test_build_page_definition_parses_kanban_page() -> None:
    page = _build_page_definition(
        "document",
        _kanban_page_raw(),
        context="Addon document",
    )

    assert page.type == "kanban"
    assert page.api_route == "/api/document/documents/"
    assert page.kanban == {
        "groupBy": "content_type",
        "titleField": "name",
        "cardFields": [],
    }
    assert "content_type" in page.fields
    assert "name" in page.fields


def test_page_definition_as_dict_includes_kanban() -> None:
    page = PageDefinition(
        page_id="document.document.kanban",
        addon="document",
        type="kanban",
        path="/document/documents/kanban",
        model="document.document",
        kanban={
            "groupBy": "content_type",
            "titleField": "name",
            "cardFields": [],
        },
    )

    payload = page.as_dict()
    assert payload["kanban"]["groupBy"] == "content_type"


def test_has_list_page_for_route_detects_existing_list_page() -> None:
    registry = PageRegistry()
    original_items = list(page_registry.items())
    page_registry.clear()
    try:
        list_page = PageDefinition(
            page_id="document.document.list",
            addon="document",
            type="list",
            path="/document/documents",
            model="document.document",
            api_route="/api/document/documents/",
        )
        kanban_page = PageDefinition(
            page_id="document.document.kanban",
            addon="document",
            type="kanban",
            path="/document/documents/kanban",
            model="document.document",
            api_route="/api/document/documents/",
        )
        page_registry.register(list_page)
        page_registry.register(kanban_page)

        assert _has_list_page_for_route(kanban_page) is True
        assert _has_list_page_for_route(list_page) is False
    finally:
        page_registry.clear()
        for page in original_items:
            page_registry.register(page)
