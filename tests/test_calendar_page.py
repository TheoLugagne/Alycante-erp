"""Tests for calendar page type parsing, routing, and field validation."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from alycante.exceptions import AlycanteError
from alycante.http.binding import (
    _create_list_view,
    _has_list_page_for_route,
    _register_model_page_route,
)
from alycante.http.pages import (
    PageDefinition,
    _apply_filtered_page_fields,
    _build_page_definition,
    api_route_for_page,
    page_registry,
)
from alycante.http.registry import route_registry
from alycante.http.tsx_pages import parse_calendar_config
from alycante.orm.fields_numerics import Integer
from alycante.orm.fields_relational import Many2One
from alycante.orm.fields_selection import Selection
from alycante.orm.fields_temporal import Date, Datetime
from alycante.orm.fields_textual import Char


def _calendar_raw(**overrides: object) -> dict[str, object]:
    raw: dict[str, object] = {
        "id": "calendar.event.calendar",
        "type": "calendar",
        "path": "/calendar",
        "model": "calendar.event",
        "fields": ["name"],
        "calendar": {
            "dateStart": "date_start",
            "dateStop": "date_stop",
            "titleField": "name",
            "colorField": "event_type_id",
            "allDayField": "all_day",
        },
    }
    raw.update(overrides)
    return raw


class _EventModel:
    _fields = {
        "name": Char(),
        "date_start": Datetime(),
        "date_stop": Date(),
        "all_day": Char(),
        "event_type_id": Many2One("calendar.event.type"),
        "label": Char(),
        "status": Selection([("open", "Open")]),
        "notes": Integer(),
    }


def _env():
    env = MagicMock()
    env.registry = {"calendar.event": _EventModel}
    return env


def _page_with_calendar(**calendar: object) -> PageDefinition:
    return PageDefinition(
        page_id="calendar.event.calendar",
        addon="calendar",
        type="calendar",
        path="/calendar",
        model="calendar.event",
        fields=["name", "date_start", "date_stop", "event_type_id", "all_day"],
        field_specs=[
            {"name": "name"},
            {"name": "date_start"},
            {"name": "date_stop"},
            {"name": "event_type_id"},
            {"name": "all_day"},
        ],
        calendar={
            "dateStart": "date_start",
            "dateStop": "date_stop",
            "titleField": "name",
            "colorField": "event_type_id",
            "allDayField": "all_day",
            **calendar,
        },
    )


def test_api_route_for_page_calendar_uses_collection_route() -> None:
    assert api_route_for_page("calendar", "calendar/events") == "/api/calendar/events/"


def test_parse_calendar_config_requires_date_start() -> None:
    with pytest.raises(AlycanteError, match="calendar.dateStart"):
        parse_calendar_config(
            {"calendar": {"titleField": "name"}},
            page_type="calendar",
            context="test",
        )


def test_parse_calendar_config_requires_object_on_calendar_page() -> None:
    with pytest.raises(AlycanteError, match="requires a 'calendar' object"):
        parse_calendar_config({}, page_type="calendar", context="test")


def test_parse_calendar_config_rejects_calendar_on_form_page() -> None:
    with pytest.raises(AlycanteError, match="only allowed for type 'list' or 'calendar'"):
        parse_calendar_config(
            {"calendar": {"dateStart": "date_start"}},
            page_type="form",
            context="test",
        )


def test_parse_calendar_config_allows_calendar_on_list_page() -> None:
    parsed = parse_calendar_config(
        {"calendar": {"dateStart": "date_start", "dateStop": "date_stop"}},
        page_type="list",
        context="test",
    )
    assert parsed == {
        "dateStart": "date_start",
        "dateStop": "date_stop",
        "titleField": "name",
    }


def test_build_page_definition_parses_calendar_page() -> None:
    page = _build_page_definition(
        "calendar",
        _calendar_raw(),
        context="Addon calendar",
    )

    assert page.type == "calendar"
    assert page.api_route == "/api/calendar/events/"
    assert page.calendar == {
        "dateStart": "date_start",
        "dateStop": "date_stop",
        "titleField": "name",
        "colorField": "event_type_id",
        "allDayField": "all_day",
    }
    assert page.fields == [
        "name",
        "date_start",
        "date_stop",
        "event_type_id",
        "all_day",
    ]


def test_build_page_definition_parses_list_page_with_calendar() -> None:
    page = _build_page_definition(
        "calendar",
        _calendar_raw(
            id="calendar.event.list",
            type="list",
            path="/calendar/events",
            fields=["name"],
            calendar={"dateStart": "starts_on"},
        ),
        context="Addon calendar",
    )

    assert page.type == "list"
    assert page.calendar == {"dateStart": "starts_on", "titleField": "name"}
    assert page.fields == ["name", "starts_on"]


def test_page_definition_as_dict_includes_calendar() -> None:
    page = _page_with_calendar()
    assert page.as_dict()["calendar"]["dateStart"] == "date_start"


def test_apply_filtered_page_fields_rejects_non_date_start() -> None:
    page = _page_with_calendar(dateStart="notes")
    with pytest.raises(AlycanteError, match="calendar.dateStart"):
        _apply_filtered_page_fields(_env(), page)


def test_apply_filtered_page_fields_rejects_non_date_stop() -> None:
    page = _page_with_calendar(dateStop="notes")
    with pytest.raises(AlycanteError, match="calendar.dateStop"):
        _apply_filtered_page_fields(_env(), page)


def test_apply_filtered_page_fields_rejects_invalid_color_field() -> None:
    page = _page_with_calendar(colorField="notes")
    with pytest.raises(AlycanteError, match="calendar.colorField"):
        _apply_filtered_page_fields(_env(), page)


def test_apply_filtered_page_fields_accepts_date_and_color_fields() -> None:
    page = _page_with_calendar(colorField="label")
    _apply_filtered_page_fields(_env(), page)
    assert page.fields == ["name", "date_start", "date_stop", "event_type_id", "all_day"]


def test_has_list_page_for_route_detects_existing_list_page() -> None:
    original_items = list(page_registry.items())
    page_registry.clear()
    try:
        list_page = PageDefinition(
            page_id="calendar.event.list",
            addon="calendar",
            type="list",
            path="/calendar/events",
            model="calendar.event",
            api_route="/api/calendar/events/",
        )
        calendar_page = PageDefinition(
            page_id="calendar.event.calendar",
            addon="calendar",
            type="calendar",
            path="/calendar",
            model="calendar.event",
            api_route="/api/calendar/events/",
        )
        page_registry.register(list_page)
        page_registry.register(calendar_page)

        assert _has_list_page_for_route(calendar_page) is True
        assert _has_list_page_for_route(list_page) is False
    finally:
        page_registry.clear()
        for page in original_items:
            page_registry.register(page)


def test_register_model_page_route_skips_calendar_when_list_exists() -> None:
    original_pages = list(page_registry.items())
    original_routes = list(route_registry.items())
    page_registry.clear()
    route_registry.clear()
    try:
        list_page = PageDefinition(
            page_id="calendar.event.list",
            addon="calendar",
            type="list",
            path="/calendar/events",
            model="calendar.event",
            api_route="/api/calendar/events/",
        )
        calendar_page = PageDefinition(
            page_id="calendar.event.calendar",
            addon="calendar",
            type="calendar",
            path="/calendar",
            model="calendar.event",
            api_route="/api/calendar/events/",
        )
        page_registry.register(list_page)
        page_registry.register(calendar_page)
        _register_model_page_route(calendar_page, methods=("GET", "POST"))

        assert route_registry.items() == []
    finally:
        page_registry.clear()
        route_registry.clear()
        for page in original_pages:
            page_registry.register(page)
        for route in original_routes:
            route_registry.register(route)


def test_register_model_page_route_binds_calendar_collection_without_list() -> None:
    original_pages = list(page_registry.items())
    original_routes = list(route_registry.items())
    page_registry.clear()
    route_registry.clear()
    try:
        calendar_page = PageDefinition(
            page_id="calendar.event.calendar",
            addon="calendar",
            type="calendar",
            path="/calendar",
            model="calendar.event",
            fields=["name", "date_start"],
            api_route="/api/calendar/events/",
        )
        page_registry.register(calendar_page)
        _register_model_page_route(calendar_page, methods=("GET", "POST"))

        route = route_registry.get("calendar.event.calendar")
        assert route.path == "calendar/events/"
        assert route.methods == ("GET", "POST")
    finally:
        page_registry.clear()
        route_registry.clear()
        for page in original_pages:
            page_registry.register(page)
        for route in original_routes:
            route_registry.register(route)


def test_list_view_search_includes_calendar_dates_without_replacing_search() -> None:
    page = PageDefinition(
        page_id="demo.calendar",
        addon="demo",
        type="list",
        path="/demo",
        model="demo.item",
        search={"name": "ilike"},
        calendar={
            "dateStart": "date_start",
            "dateStop": "date_stop",
            "titleField": "name",
        },
    )
    view = _create_list_view(page)
    assert view.search_filters["name"] == ("name", "ilike")
    assert view.search_filters["date_start"] == ("date_start", "<=")
    assert view.search_filters["date_stop"] == ("date_stop", "<=")
    assert "date_start" not in page.search
