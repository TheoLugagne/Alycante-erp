"""Calendar RRULE helpers and event recurrence sync (no database)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from alycante.addons.calendar.models.Event import Event
from alycante.addons.calendar.models.rrule import (
    build_rrule,
    normalize_rrule,
    parse_structured_rrule,
    rrule_is_structured,
)
from alycante.exceptions import ValidationError
from alycante.http.pages import load_view_registries, page_registry, view_menu_registry
from alycante.orm.fields_relational import validate_relational_fields
from alycante.orm.models import ModelRegistry


def test_build_rrule_omits_default_interval_and_formats_until() -> None:
    until = datetime(2026, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
    rule = build_rrule("weekly", 1, "MO,WE", until, None)

    assert rule == "FREQ=WEEKLY;BYDAY=MO,WE;UNTIL=20261231T235959Z"
    assert build_rrule("daily", 2, None, None, 5) == "FREQ=DAILY;INTERVAL=2;COUNT=5"
    assert build_rrule(None, 1, None, None, None) is None


def test_structured_rrule_round_trip_and_rich_rules() -> None:
    original = "RRULE:FREQ=MONTHLY;INTERVAL=1;COUNT=3"
    parsed = parse_structured_rrule(original)

    assert parsed == {
        "freq": "monthly",
        "interval": 1,
        "byday": None,
        "until": None,
        "count": 3,
    }
    assert build_rrule("monthly", 1, None, None, 3) == "FREQ=MONTHLY;COUNT=3"
    assert normalize_rrule(original) == "FREQ=MONTHLY;INTERVAL=1;COUNT=3"
    assert rrule_is_structured("FREQ=WEEKLY;BYDAY=MO,WE")
    assert rrule_is_structured(None)
    assert rrule_is_structured("")
    assert not rrule_is_structured("FREQ=MONTHLY;BYSETPOS=-1;BYDAY=MO")
    assert not rrule_is_structured("FREQ=MONTHLY;BYDAY=1MO")
    assert not rrule_is_structured("FREQ=DAILY;UNTIL=20260101T000000Z;COUNT=2")
    assert parse_structured_rrule("FREQ=MONTHLY;BYSETPOS=-1;BYDAY=MO") is None


def test_create_vals_rebuild_structured_rule_and_keep_custom_rule() -> None:
    weekly = {
        "name": "Standup",
        "date_start": "2026-11-09T09:00:00",
        "freq": "weekly",
        "byday": "mo, we",
        "interval": 1,
    }
    Event._prepare_create_vals(None, weekly)
    assert weekly["byday"] == "MO,WE"
    assert weekly["rrule"] == "FREQ=WEEKLY;BYDAY=MO,WE"

    custom = {
        "name": "Close",
        "date_start": "2026-11-09T09:00:00",
        "freq": "daily",
        "interval": 2,
        "rrule": "FREQ=MONTHLY;BYSETPOS=-1;BYDAY=MO",
    }
    Event._prepare_create_vals(None, custom)
    assert custom["rrule"] == "FREQ=MONTHLY;BYSETPOS=-1;BYDAY=MO"
    assert custom["freq"] is None
    assert custom["interval"] is None


def test_create_vals_reject_until_and_count_together() -> None:
    vals = {
        "date_start": "2026-11-09T09:00:00",
        "date_stop": "2026-11-09T08:00:00",
        "freq": "daily",
        "until": "2026-12-01T00:00:00",
        "count": 3,
    }
    with pytest.raises(ValidationError, match="both an end date and a count"):
        Event._prepare_create_vals(None, vals)


def test_create_vals_reject_end_before_start() -> None:
    vals = {
        "date_start": "2026-11-09T10:00:00",
        "date_stop": "2026-11-09T09:00:00",
    }
    with pytest.raises(ValidationError, match="End must not precede start"):
        Event._prepare_create_vals(None, vals)


def test_sync_update_rebuilds_simple_rule_and_clears_custom_fields() -> None:
    rebuilt = Event._sync_update(
        {
            "id": 1,
            "freq": "weekly",
            "interval": 1,
            "byday": "mo,we",
            "until": None,
            "count": None,
            "rrule": "FREQ=DAILY",
        },
        {"freq": "weekly", "byday": "mo,we"},
    )
    assert rebuilt == {
        "byday": "MO,WE",
        "rrule": "FREQ=WEEKLY;BYDAY=MO,WE",
    }

    cleared = Event._sync_update(
        {
            "id": 2,
            "freq": "daily",
            "interval": 1,
            "byday": None,
            "until": None,
            "count": None,
            "rrule": "FREQ=MONTHLY;BYSETPOS=-1;BYDAY=MO",
        },
        {"name": "Close"},
    )
    assert cleared == {"freq": None, "interval": None}
    assert "rrule" not in cleared


def test_calendar_pages_and_relations() -> None:
    from alycante.addons.calendar.models import Event as EventModel
    from alycante.addons.calendar.models import EventType, Source

    registry = ModelRegistry()
    for model in (EventType, Source, EventModel):
        registry._models[model._name] = model
    validate_relational_fields(registry)

    load_view_registries(["calendar"])
    calendar_page = page_registry.get("calendar.event.calendar")
    assert calendar_page.type == "calendar"
    assert calendar_page.path == "/calendar"
    assert calendar_page.calendar["dateStart"] == "date_start"
    assert page_registry.get("calendar.event.list").type == "list"
    assert page_registry.get("calendar.event.form").path == "/calendar/events/:id"
    assert page_registry.get("calendar.event.type.list").api_prefix == "calendar/event-types"
    assert page_registry.get("calendar.source.form").model == "calendar.source"
    sync_action = page_registry.get("calendar.source.list").actions[0]
    assert sync_action["id"] == "calendar.source.sync"
    assert sync_action["type"] == "api"
    assert sync_action["method"] == "POST"
    assert sync_action["api"] == "/api/calendar/sources/<id>/sync/"
    assert sync_action["visible"] == "single"
    assert "missing from the feed" in sync_action["confirm"]
    menu = view_menu_registry.get("calendar.calendar")
    assert menu.page == "calendar.event.calendar"
    assert menu.parent_id == "calendar.menu"
