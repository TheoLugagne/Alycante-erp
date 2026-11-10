"""Calendar occurrence expansion and the occurrences HTTP endpoint (no database)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from unittest.mock import patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.addons.calendar.controllers.occurrences import CalendarOccurrencesView
from alycante.addons.calendar.models.Event import Event, _master_domain, _moved_exception_domain
from alycante.addons.calendar.models.occurrences import (
    CalendarEvent,
    OccurrenceExpansionError,
    occurrences_in_window,
)
from alycante.exceptions import ValidationError
from alycante.http.auth import login_user
from alycante.http.registry import route_registry
from alycante.modules.registry import _import_controller_modules
from alycante.orm.domains import parse_domain

UTC = timezone.utc
WINDOW_START = datetime(2026, 11, 9, 0, 0, tzinfo=UTC)
WINDOW_END = datetime(2026, 11, 15, 23, 59, tzinfo=UTC)


def _at(day: int, hour: int = 9, minute: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=UTC)


def _event(**overrides: Any) -> CalendarEvent:
    values: dict[str, Any] = {
        "id": 1,
        "name": "Standup",
        "date_start": _at(9),
        "date_stop": _at(9, 10),
    }
    values.update(overrides)
    return CalendarEvent(**values)


def _row(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "id": 1,
        "name": "Standup",
        "date_start": _at(9),
        "date_stop": _at(9, 10),
        "all_day": False,
        "rrule": None,
        "exdates": None,
        "series_id": None,
        "recurrence_origin": None,
        "event_type_id": 7,
        "location": "Room",
    }
    values.update(overrides)
    return values


class _Rows:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def read(self, fields: Any = None) -> list[dict[str, Any]]:
        return list(self._rows)

    def exists(self) -> _Rows:
        return self


class _ScriptedModel:
    def __init__(
        self,
        batches: list[list[dict[str, Any]]],
        browse_rows: list[dict[str, Any]] | None = None,
    ) -> None:
        self.batches = [list(batch) for batch in batches]
        self.browse_rows = list(browse_rows or [])
        self.domains: list[Any] = []
        self.browsed: list[int] | None = None

    def search(self, domain: Any, order: str | None = None) -> _Rows:
        self.domains.append(domain)
        if not self.batches:
            raise AssertionError("unexpected search")
        return _Rows(self.batches.pop(0))

    def browse(self, ids: list[int]) -> _Rows:
        self.browsed = list(ids)
        return _Rows(self.browse_rows)


def _env(model: _ScriptedModel) -> Any:
    env: dict[str, Any] = {"calendar.event": model}
    return env


def _spans(events: list[CalendarEvent], **kwargs: Any) -> list[tuple[Any, ...]]:
    return [
        (
            item.id,
            item.occurrence_start,
            item.date_start,
            item.date_stop,
            item.computed,
            item.name,
        )
        for item in occurrences_in_window(events, WINDOW_START, WINDOW_END, **kwargs)
    ]


def test_simple_event_overlaps_window_and_keeps_identity() -> None:
    early = _event(id=2, name="Earlier", date_start=_at(8, 8), date_stop=_at(8, 9))
    spanning = _event(
        id=3,
        name="Span",
        date_start=_at(8, 23),
        date_stop=_at(9, 1),
    )
    point = _event(id=4, name="Point", date_start=_at(10, 12), date_stop=None)
    before = _event(id=5, name="Before", date_start=_at(1, 9), date_stop=_at(1, 10))

    found = occurrences_in_window(
        [_event(), early, spanning, point, before],
        WINDOW_START,
        WINDOW_END,
    )

    assert [(item.id, item.computed, item.name) for item in found] == [
        (3, False, "Span"),
        (1, False, "Standup"),
        (4, False, "Point"),
    ]
    standup = found[1]
    assert standup.occurrence_start == standup.date_start == _at(9)
    assert standup.date_stop == _at(9, 10)
    assert standup.series_id is None


def test_series_is_clipped_to_the_window_and_keeps_duration() -> None:
    series = _event(rrule="FREQ=DAILY", date_start=_at(8), date_stop=_at(8, 10))

    found = occurrences_in_window([series], WINDOW_START, WINDOW_END)

    assert [item.date_start for item in found] == [_at(day) for day in range(9, 16)]
    assert [item.date_stop for item in found] == [_at(day, 10) for day in range(9, 16)]
    assert {item.id for item in found} == {1}
    assert all(item.computed and item.occurrence_start == item.date_start for item in found)


def test_until_and_count_stop_the_series() -> None:
    window_end = datetime(2026, 11, 20, 23, 59, tzinfo=UTC)
    until = _event(rrule="FREQ=DAILY;UNTIL=20261111T090000Z")
    counted = _event(id=2, rrule="FREQ=DAILY;COUNT=3")
    date_until = _event(id=3, rrule="FREQ=DAILY;UNTIL=20261111")

    until_days = [
        item.date_start.day
        for item in occurrences_in_window([until], WINDOW_START, window_end)
    ]
    count_days = [
        item.date_start.day
        for item in occurrences_in_window([counted], WINDOW_START, window_end)
    ]
    date_until_days = [
        item.date_start.day
        for item in occurrences_in_window([date_until], WINDOW_START, window_end)
    ]

    assert until_days == [9, 10, 11]
    assert count_days == [9, 10, 11]
    assert date_until_days == [9, 10, 11]


def test_rich_monthly_rule_uses_dateutil() -> None:
    series = _event(
        date_start=_at(9),
        date_stop=_at(9, 10),
        rrule="FREQ=MONTHLY;BYDAY=MO;BYSETPOS=-1",
    )
    found = occurrences_in_window(
        [series],
        datetime(2026, 11, 1, tzinfo=UTC),
        datetime(2026, 12, 31, 23, 59, tzinfo=UTC),
    )

    assert [item.date_start for item in found] == [
        datetime(2026, 11, 30, 9, 0, tzinfo=UTC),
        datetime(2026, 12, 28, 9, 0, tzinfo=UTC),
    ]
    assert all(item.computed and item.id == 1 for item in found)


def test_exdates_remove_a_day_or_an_instant() -> None:
    series = _event(
        rrule="FREQ=DAILY",
        exdates="2026-11-11\n\n20261112T090000Z\n",
    )

    days = [item.date_start.day for item in occurrences_in_window([series], WINDOW_START, WINDOW_END)]

    assert days == [9, 10, 13, 14, 15]


def test_exception_replaces_the_slot_and_can_move_out_of_the_window() -> None:
    master = _event(rrule="FREQ=DAILY")
    moved = _event(
        id=8,
        name="Moved",
        date_start=_at(11, 11),
        date_stop=_at(11, 12),
        series_id=1,
        recurrence_origin=_at(11),
        event_type_id=4,
        location="Desk",
    )
    gone = _event(
        id=9,
        name="Gone",
        date_start=datetime(2026, 11, 20, 9, 0, tzinfo=UTC),
        date_stop=datetime(2026, 11, 20, 10, 0, tzinfo=UTC),
        series_id=1,
        recurrence_origin=_at(12),
    )

    found = occurrences_in_window([master, moved, gone], WINDOW_START, WINDOW_END)
    by_day = {item.occurrence_start.day: item for item in found}

    assert by_day[11].id == 8
    assert by_day[11].computed is False
    assert by_day[11].name == "Moved"
    assert by_day[11].date_start == _at(11, 11)
    assert by_day[11].date_stop == _at(11, 12)
    assert by_day[11].occurrence_start == _at(11)
    assert by_day[11].series_id == 1
    assert by_day[11].recurrence_origin == _at(11)
    assert by_day[11].event_type_id == 4
    assert by_day[11].location == "Desk"
    assert 12 not in by_day
    assert by_day[9].computed is True and by_day[9].id == 1

    later = occurrences_in_window(
        [_event(rrule="FREQ=DAILY;UNTIL=20261115T090000Z"), moved, gone],
        datetime(2026, 11, 20, 0, 0, tzinfo=UTC),
        datetime(2026, 11, 20, 23, 59, tzinfo=UTC),
    )
    assert [(item.id, item.name, item.computed) for item in later] == [(9, "Gone", False)]


def test_exception_wins_over_exdate_and_lower_id_wins() -> None:
    master = _event(rrule="FREQ=DAILY", exdates="2026-11-11")
    first = _event(
        id=3,
        name="First",
        date_start=_at(11, 15),
        date_stop=_at(11, 16),
        series_id=1,
        recurrence_origin=_at(11),
    )
    second = _event(
        id=4,
        name="Second",
        date_start=_at(11, 18),
        date_stop=_at(11, 19),
        series_id=1,
        recurrence_origin=_at(11),
    )

    found = occurrences_in_window([master, second, first], WINDOW_START, WINDOW_END)
    replaced = next(item for item in found if item.occurrence_start == _at(11))

    assert replaced.id == 3
    assert replaced.name == "First"


def test_exception_moved_into_the_window_from_outside_the_lookback() -> None:
    master = _event(rrule="FREQ=DAILY;COUNT=20")
    brought = _event(
        id=6,
        name="Brought",
        date_start=_at(14, 16),
        date_stop=_at(14, 17),
        series_id=1,
        recurrence_origin=datetime(2026, 10, 1, 9, 0, tzinfo=UTC),
    )

    found = occurrences_in_window([master, brought], WINDOW_START, WINDOW_END)
    brought_rows = [item for item in found if item.id == 6]

    assert len(brought_rows) == 1
    assert brought_rows[0].date_start == _at(14, 16)
    assert any(item.computed and item.date_start == _at(9) for item in found)


def test_all_day_exclusive_end_is_preserved_on_each_occurrence() -> None:
    series = _event(
        all_day=True,
        date_start=datetime(2026, 11, 9, tzinfo=UTC),
        date_stop=datetime(2026, 11, 10, tzinfo=UTC),
        rrule="FREQ=DAILY;COUNT=2",
    )

    found = occurrences_in_window(
        [series],
        datetime(2026, 11, 9, tzinfo=UTC),
        datetime(2026, 11, 12, 23, 59, tzinfo=UTC),
    )
    next_day = occurrences_in_window(
        [series],
        datetime(2026, 11, 11, tzinfo=UTC),
        datetime(2026, 11, 11, 23, 59, tzinfo=UTC),
    )

    assert [(item.date_start, item.date_stop, item.all_day) for item in found] == [
        (datetime(2026, 11, 9, tzinfo=UTC), datetime(2026, 11, 10, tzinfo=UTC), True),
        (datetime(2026, 11, 10, tzinfo=UTC), datetime(2026, 11, 11, tzinfo=UTC), True),
    ]
    assert next_day == []


def test_naive_datetimes_are_utc_and_bad_rules_raise() -> None:
    series = CalendarEvent(
        id=1,
        name="Naive",
        date_start=datetime(2026, 11, 9, 9, 0),
        date_stop=datetime(2026, 11, 9, 10, 0),
        rrule="FREQ=DAILY;COUNT=1",
    )
    found = occurrences_in_window([series], WINDOW_START, WINDOW_END)

    assert found[0].date_start == _at(9)
    with pytest.raises(OccurrenceExpansionError) as limit_error:
        occurrences_in_window([_event(rrule="FREQ=DAILY")], WINDOW_START, WINDOW_END, limit=2)
    assert limit_error.value.code == "limit"
    with pytest.raises(OccurrenceExpansionError) as rule_error:
        occurrences_in_window([_event(rrule="FREQ=NEVER")], WINDOW_START, WINDOW_END)
    assert rule_error.value.code == "rule"
    with pytest.raises(OccurrenceExpansionError) as exdate_error:
        occurrences_in_window(
            [_event(rrule="FREQ=DAILY", exdates="tomorrow")],
            WINDOW_START,
            WINDOW_END,
        )
    assert exdate_error.value.code == "exdate"
    with pytest.raises(OccurrenceExpansionError) as window_error:
        occurrences_in_window([_event()], WINDOW_END, WINDOW_START)
    assert window_error.value.code == "window"


def test_master_domain_selects_overlapping_rows_and_open_series() -> None:
    start = datetime(2026, 11, 9, 0, 0)
    end = datetime(2026, 11, 15, 23, 59)
    master_sql, master_params = parse_domain(_master_domain(start, end), Event)
    moved_sql, moved_params = parse_domain(_moved_exception_domain(start, end), Event)

    assert 'series_id" IS NULL' in master_sql
    assert 'rrule" IS NOT NULL' in master_sql
    assert 'rrule" IS NULL' in master_sql
    assert 'until" IS NULL' in master_sql
    assert 'date_stop" IS NULL' in master_sql
    assert master_params == [start, end, start, end]
    assert 'series_id" IS NOT NULL' in moved_sql
    assert moved_params == [start, end]


def test_model_method_expands_rows_and_rescues_a_moved_exception() -> None:
    master = _row(rrule="FREQ=WEEKLY;BYDAY=MO,WE", exdates="2026-11-11")
    model = _ScriptedModel([[master], [], []])
    found = Event._calendar_occurrences(_env(model), "2026-11-09T00:00:00Z", "2026-11-15T23:59:59Z")

    assert [item["date_start"] for item in found] == [_at(9)]
    assert found[0]["computed"] is True
    assert found[0]["event_type_id"] == 7
    assert found[0]["location"] == "Room"
    assert len(model.domains) == 3

    rescued_master = _row(
        rrule="FREQ=DAILY;UNTIL=20261101T090000Z",
        date_start=datetime(2026, 10, 1, 9, 0, tzinfo=UTC),
        date_stop=datetime(2026, 10, 1, 10, 0, tzinfo=UTC),
    )
    rescued_exception = _row(
        id=8,
        name="Moved in",
        date_start=_at(12, 15),
        date_stop=_at(12, 16),
        series_id=1,
        recurrence_origin=datetime(2026, 10, 2, 9, 0, tzinfo=UTC),
        rrule=None,
    )
    rescue = _ScriptedModel(
        [[], [rescued_exception], []],
        browse_rows=[rescued_master],
    )
    rescued = Event._calendar_occurrences(_env(rescue), WINDOW_START, WINDOW_END)

    assert [(item["id"], item["name"], item["computed"]) for item in rescued] == [
        (8, "Moved in", False)
    ]
    assert rescue.browsed == [1]


def test_model_method_rejects_a_bad_window_and_a_bad_rule() -> None:
    with pytest.raises(ValidationError, match="requires a start and an end"):
        Event._calendar_occurrences(_env(_ScriptedModel([])), None, WINDOW_END)
    with pytest.raises(ValidationError, match="Invalid calendar window"):
        Event._calendar_occurrences(_env(_ScriptedModel([])), "soon", WINDOW_END)
    with pytest.raises(ValidationError, match="must not precede"):
        Event._calendar_occurrences(_env(_ScriptedModel([])), WINDOW_END, WINDOW_START)

    model = _ScriptedModel([[_row(rrule="NOT A RULE")], [], []])
    with pytest.raises(ValidationError, match="recurrence rule is invalid"):
        Event._calendar_occurrences(_env(model), WINDOW_START, WINDOW_END)


def _attach_session(request: Any, user_id: int = 1) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


class _AuthEnv:
    def sudo(self) -> _AuthEnv:
        return self

    def __getitem__(self, name: str) -> Any:
        return self

    def browse(self, uid: int) -> _AuthEnv:
        return self

    def exists(self) -> _AuthEnv:
        return self

    def read(self, fields: list[str]) -> list[dict[str, Any]]:
        return [{"is_active": True}]


def test_occurrences_route_and_http_contract() -> None:
    route_registry.unregister_module("calendar")
    _import_controller_modules("calendar")
    route = route_registry.get("calendar.events.occurrences")
    assert route.path == "calendar/events/occurrences/"
    assert route.methods == ("GET",)
    assert route.module == "calendar"
    route_registry.unregister_module("calendar")

    factory = APIRequestFactory()
    anonymous = factory.get("/api/calendar/events/occurrences/")
    anonymous.session = SessionStore()
    denied = CalendarOccurrencesView.as_view()(anonymous)
    assert denied.status_code == status.HTTP_401_UNAUTHORIZED

    request = factory.get(
        "/api/calendar/events/occurrences/",
        {"start": "2026-11-09T00:00:00Z", "end": "2026-11-15T23:59:59Z"},
    )
    _attach_session(request)
    payload = [
        {
            "id": 1,
            "occurrence_start": _at(9),
            "date_start": _at(9),
            "date_stop": _at(9, 10),
            "computed": True,
            "name": "Standup",
            "all_day": False,
            "event_type_id": 7,
            "location": "Room",
            "series_id": None,
            "recurrence_origin": None,
            "rrule": "FREQ=DAILY",
        }
    ]
    with (
        patch("alycante.http.views.get_env", return_value=_AuthEnv()),
        patch(
            "alycante.addons.calendar.controllers.occurrences.get_env",
            return_value=_AuthEnv(),
        ),
        patch(
            "alycante.addons.calendar.controllers.occurrences.Event._calendar_occurrences",
            return_value=payload,
        ),
    ):
        response = CalendarOccurrencesView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == [
        {
            "id": 1,
            "occurrence_start": "2026-11-09T09:00:00Z",
            "date_start": "2026-11-09T09:00:00Z",
            "date_stop": "2026-11-09T10:00:00Z",
            "computed": True,
            "name": "Standup",
            "all_day": False,
            "event_type_id": 7,
            "location": "Room",
            "series_id": None,
            "recurrence_origin": None,
            "rrule": "FREQ=DAILY",
        }
    ]

    missing = factory.get("/api/calendar/events/occurrences/", {"start": "2026-11-09T00:00:00Z"})
    _attach_session(missing)
    with (
        patch("alycante.http.views.get_env", return_value=_AuthEnv()),
        patch(
            "alycante.addons.calendar.controllers.occurrences.get_env",
            return_value=_AuthEnv(),
        ),
    ):
        rejected = CalendarOccurrencesView.as_view()(missing)
    assert rejected.status_code == status.HTTP_400_BAD_REQUEST
