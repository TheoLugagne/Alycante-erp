"""ICS parsing, SSRF guard, and calendar source sync. No PostgreSQL."""

from __future__ import annotations

import socket
from datetime import datetime
from typing import Any
from unittest.mock import patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.addons.calendar.controllers.sync import CalendarSourceSyncView
from alycante.addons.calendar.models.fetch import (
    MAX_BYTES,
    _limited_body,
    fetch_ics,
    validate_fetch_target,
)
from alycante.addons.calendar.models.ics import parse_ics
from alycante.addons.calendar.models.rrule import rrule_is_structured
from alycante.addons.calendar.models.sync import sync_source
from alycante.exceptions import MissingError, ValidationError
from alycante.http.auth import login_user
from alycante.http.registry import route_registry
from alycante.modules.registry import _import_controller_modules

FEED = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Alycante//EN
BEGIN:VEVENT
UID:simple-1
SUMMARY:Planning
DTSTART:20261109T090000Z
DTEND:20261109T100000Z
DESCRIPTION:Hello\\, world
LOCATION:Room A
END:VEVENT
BEGIN:VEVENT
UID:allday-1
SUMMARY:Offsite
DTSTART;VALUE=DATE:20261110
DTEND;VALUE=DATE:20261112
END:VEVENT
BEGIN:VEVENT
UID:series-1
SUMMARY:Standup
DTSTART:20261109T090000Z
DTEND:20261109T093000Z
RRULE:FREQ=WEEKLY;BYDAY=MO,WE;UNTIL=20261201
EXDATE:20261111T090000Z,20261125T090000Z
EXDATE;VALUE=DATE:20261118
END:VEVENT
BEGIN:VEVENT
UID:series-1
SUMMARY:Standup moved
DTSTART:20261111T110000Z
DTEND:20261111T113000Z
RECURRENCE-ID:20261111T090000Z
END:VEVENT
BEGIN:VEVENT
UID:gone
SUMMARY:Old
DTSTART:20261109T120000Z
STATUS:CANCELLED
END:VEVENT
END:VCALENDAR
"""

PARIS = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VTIMEZONE
TZID:Europe/Paris
BEGIN:STANDARD
DTSTART:19701025T030000
RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU
TZOFFSETFROM:+0200
TZOFFSETTO:+0100
END:STANDARD
END:VTIMEZONE
BEGIN:VEVENT
UID:rich-1
SUMMARY:Rich
DTSTART;TZID=Europe/Paris:20261109T090000
DTEND;TZID=Europe/Paris:20261109T100000
RRULE:FREQ=MONTHLY;BYDAY=MO;BYSETPOS=-1
END:VEVENT
BEGIN:VEVENT
UID:dur-1
SUMMARY:Duration
DTSTART:20261109T150000Z
DURATION:PT45M
END:VEVENT
END:VCALENDAR
"""


def test_parse_simple_all_day_series_and_exception() -> None:
    feed = parse_ics(FEED)
    by_uid = {event.external_uid: event for event in feed.events}

    simple = by_uid["simple-1"]
    assert simple.name == "Planning"
    assert simple.date_start == datetime(2026, 11, 9, 9, 0)
    assert simple.date_stop == datetime(2026, 11, 9, 10, 0)
    assert simple.all_day is False
    assert simple.description == "Hello, world"
    assert simple.location == "Room A"
    assert simple.rrule is None
    assert simple.recurrence_origin is None

    allday = by_uid["allday-1"]
    assert allday.all_day is True
    assert allday.date_start == datetime(2026, 11, 10, 0, 0)
    assert allday.date_stop == datetime(2026, 11, 12, 0, 0)

    series = by_uid["series-1"]
    assert series.rrule is not None
    assert "FREQ=WEEKLY" in series.rrule
    assert "BYDAY=MO,WE" in series.rrule
    assert "UNTIL=20261201" in series.rrule
    assert rrule_is_structured(series.rrule) is True
    assert series.exdates == "20261111T090000Z\n20261125T090000Z\n20261118"

    moved = by_uid["series-1#20261111T090000Z"]
    assert moved.uid == "series-1"
    assert moved.name == "Standup moved"
    assert moved.recurrence_origin == datetime(2026, 11, 11, 9, 0)
    assert moved.date_start == datetime(2026, 11, 11, 11, 0)
    assert moved.rrule is None

    assert "gone" not in by_uid
    assert feed.cancelled_uids == frozenset({"gone"})


def test_parse_timezone_duration_and_rich_rule() -> None:
    feed = parse_ics(PARIS)
    rich = next(event for event in feed.events if event.uid == "rich-1")
    assert rich.date_start == datetime(2026, 11, 9, 8, 0)
    assert rich.date_stop == datetime(2026, 11, 9, 9, 0)
    assert rich.rrule is not None and "BYSETPOS=-1" in rich.rrule
    assert rrule_is_structured(rich.rrule) is False

    duration = next(event for event in feed.events if event.uid == "dur-1")
    assert duration.date_stop == datetime(2026, 11, 9, 15, 45)


def test_parse_rejects_a_broken_feed_and_a_missing_uid() -> None:
    with pytest.raises(ValidationError, match="not valid iCalendar"):
        parse_ics(b"not a calendar")
    with pytest.raises(ValidationError, match="not valid iCalendar"):
        parse_ics(b"")
    missing_uid = """BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:No id
DTSTART:20261109T090000Z
END:VEVENT
END:VCALENDAR
"""
    with pytest.raises(ValidationError, match="unique identifier"):
        parse_ics(missing_uid)


def _info(ip: str, port: int = 80) -> list[Any]:
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return [(family, socket.SOCK_STREAM, 6, "", (ip, port))]


def _resolver(mapping: dict[str, list[str]]):
    def getaddrinfo(host: str, port: int, *args: Any, **kwargs: Any) -> list[Any]:
        addresses = mapping[host]
        rows: list[Any] = []
        for ip in addresses:
            rows.extend(_info(ip, port))
        return rows

    return getaddrinfo


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/feed.ics",
        "http://127.0.0.1:9/feed.ics",
        "http://10.1.2.3/feed.ics",
        "http://172.16.5.5/feed.ics",
        "http://192.168.0.8/feed.ics",
        "http://169.254.169.254/latest",
        "http://0.0.0.0/",
        "http://[::1]/feed.ics",
        "http://[fe80::1]/feed.ics",
        "http://[fc00::1]/feed.ics",
        "http://localhost/feed.ics",
        "http://calendar.localhost/feed.ics",
        "http://2130706433/feed.ics",
        "http://0x7f000001/feed.ics",
        "http://0177.0.0.1/feed.ics",
        "http://127.1/feed.ics",
        "file:///etc/passwd",
        "ftp://example.com/feed.ics",
        "http:///feed.ics",
    ],
)
def test_ssrf_guard_refuses_local_and_non_http_urls(url: str) -> None:
    with pytest.raises(ValidationError, match="HTTP or HTTPS|blocked address|host is missing"):
        validate_fetch_target(url)


def test_public_ipv6_literal_is_allowed() -> None:
    target = validate_fetch_target("https://[2001:4860:4860::8888]/feed.ics")
    assert target.ip == "2001:4860:4860::8888"
    assert target.host_header == "[2001:4860:4860::8888]"
    assert target.port == 443


def test_ssrf_guard_refuses_a_name_that_resolves_to_a_private_address() -> None:
    blocked = {
        "evil.example": ["10.0.0.8"],
        "mapped.example": ["::ffff:127.0.0.1"],
        "mixed.example": ["1.1.1.1", "192.168.1.9"],
        "link.example": ["169.254.169.254"],
    }
    with patch(
        "alycante.addons.calendar.models.fetch.socket.getaddrinfo",
        side_effect=_resolver(blocked),
    ):
        for host in blocked:
            with pytest.raises(ValidationError, match="blocked address"):
                validate_fetch_target(f"http://{host}/feed.ics")


def test_ssrf_guard_pins_a_public_address_and_follows_only_public_redirects() -> None:
    calls: list[str] = []

    def transport(target: Any) -> tuple[int, str | None, bytes]:
        calls.append(target.ip)
        if target.path == "/start":
            return 302, "http://cdn.example/feed.ics", b""
        return 200, None, b"BEGIN:VCALENDAR\nEND:VCALENDAR\n"

    mapping = {"origin.example": ["1.1.1.1"], "cdn.example": ["8.8.8.8"]}
    with patch(
        "alycante.addons.calendar.models.fetch.socket.getaddrinfo",
        side_effect=_resolver(mapping),
    ):
        body = fetch_ics("https://origin.example/start", transport=transport)
        target = validate_fetch_target("https://origin.example/start")

    assert body.startswith(b"BEGIN:VCALENDAR")
    assert calls == ["1.1.1.1", "8.8.8.8"]
    assert target.scheme == "https"
    assert target.host_header == "origin.example"
    assert target.port == 443


def test_ssrf_guard_stops_a_redirect_onto_a_private_host() -> None:
    calls: list[str] = []

    def transport(target: Any) -> tuple[int, str | None, bytes]:
        calls.append(target.url)
        return 302, "http://127.0.0.1/secret", b""

    with patch(
        "alycante.addons.calendar.models.fetch.socket.getaddrinfo",
        side_effect=_resolver({"origin.example": ["1.1.1.1"]}),
    ):
        with pytest.raises(ValidationError, match="blocked address"):
            fetch_ics("http://origin.example/start", transport=transport)
    assert calls == ["http://origin.example/start"]


def test_fetch_limits_redirects_size_status_and_timeout() -> None:
    def always_redirect(target: Any) -> tuple[int, str | None, bytes]:
        hop = target.path.strip("/") or "0"
        return 302, f"http://1.1.1.1/{int(hop) + 1}", b""

    with pytest.raises(ValidationError, match="too many redirects"):
        fetch_ics("http://1.1.1.1/0", transport=always_redirect)

    def oversized(target: Any) -> tuple[int, str | None, bytes]:
        return 200, None, b"x" * (MAX_BYTES + 1)

    with pytest.raises(ValidationError, match="too large"):
        fetch_ics("http://1.1.1.1/big", transport=oversized)

    def missing(target: Any) -> tuple[int, str | None, bytes]:
        return 404, None, b""

    with pytest.raises(ValidationError, match="HTTP 404"):
        fetch_ics("http://1.1.1.1/missing", transport=missing)

    def timed_out(target: Any) -> tuple[int, str | None, bytes]:
        raise TimeoutError("slow")

    with pytest.raises(ValidationError, match="timed out"):
        fetch_ics("http://1.1.1.1/slow", transport=timed_out)

    with patch(
        "alycante.addons.calendar.models.fetch.socket.getaddrinfo",
        side_effect=socket.gaierror("nope"),
    ):
        with pytest.raises(ValidationError, match="could not be resolved"):
            validate_fetch_target("http://missing.example/feed.ics")


def test_reader_rejects_a_declared_body_over_the_cap() -> None:
    class _Response:
        def getheader(self, name: str) -> str | None:
            if name == "Content-Length":
                return str(MAX_BYTES + 1)
            return None

        def read(self, amount: int) -> bytes:
            raise AssertionError("body should not be read")

    with pytest.raises(ValidationError, match="too large"):
        _limited_body(_Response())  # type: ignore[arg-type]


class _Records:
    def __init__(self, env: _Env, model: str, ids: list[int]) -> None:
        self.env = env
        self.model = model
        self._ids = list(ids)

    def __bool__(self) -> bool:
        return bool(self._ids)

    @property
    def id(self) -> int:
        assert len(self._ids) == 1
        return self._ids[0]

    def exists(self) -> _Records:
        table = self.env.tables[self.model]
        return _Records(self.env, self.model, [i for i in self._ids if i in table])

    def read(self, fields: list[str]) -> list[dict[str, Any]]:
        table = self.env.tables[self.model]
        rows: list[dict[str, Any]] = []
        for record_id in self._ids:
            stored = table[record_id]
            row = {name: stored.get(name) for name in fields}
            row["id"] = record_id
            rows.append(row)
        return rows

    def write(self, vals: dict[str, Any]) -> bool:
        table = self.env.tables[self.model]
        for record_id in self._ids:
            table[record_id].update(vals)
        return True

    def unlink(self) -> bool:
        table = self.env.tables[self.model]
        for record_id in self._ids:
            table.pop(record_id, None)
        return True

    def create(self, vals: dict[str, Any]) -> _Records:
        record_id = self.env.next_id
        self.env.next_id += 1
        self.env.tables[self.model][record_id] = dict(vals)
        return _Records(self.env, self.model, [record_id])

    def browse(self, ids: int | list[int]) -> _Records:
        if isinstance(ids, int):
            ids = [ids]
        return _Records(self.env, self.model, list(ids))

    def search(self, domain: list[tuple[str, str, Any]]) -> _Records:
        matched: list[int] = []
        for record_id, row in self.env.tables[self.model].items():
            if all(_matches(row, term) for term in domain):
                matched.append(record_id)
        return _Records(self.env, self.model, matched)


def _matches(row: dict[str, Any], term: tuple[str, str, Any]) -> bool:
    field, operator, value = term
    assert operator == "="
    return row.get(field) == value


class _Env:
    def __init__(self) -> None:
        self.tables: dict[str, dict[int, dict[str, Any]]] = {
            "calendar.source": {},
            "calendar.event": {},
        }
        self.next_id = 1

    def sudo(self) -> _Env:
        return self

    def __getitem__(self, name: str) -> _Records:
        return _Records(self, name, [])


def _env_with_source() -> _Env:
    env = _Env()
    env.tables["calendar.source"][4] = {
        "name": "Google",
        "url": "https://calendar.example/secret.ics",
        "last_sync": None,
        "last_error": "previous",
    }
    env.tables["calendar.event"][1] = {
        "name": "By hand",
        "source_id": None,
        "external_uid": "simple-1",
        "user_id": 9,
    }
    env.tables["calendar.event"][2] = {
        "name": "Other feed",
        "source_id": 8,
        "external_uid": "simple-1",
    }
    env.tables["calendar.event"][3] = {
        "name": "Old standup",
        "source_id": 4,
        "external_uid": "series-1",
        "user_id": 7,
        "rrule": "FREQ=DAILY",
    }
    env.next_id = 10
    return env


def _names(env: _Env, source_id: int) -> dict[str, str]:
    return {
        row["external_uid"]: row["name"]
        for row in env.tables["calendar.event"].values()
        if row.get("source_id") == source_id
    }


def test_sync_upserts_rewrites_and_leaves_manual_events() -> None:
    env = _env_with_source()
    moment = datetime(2026, 11, 9, 12, 0)
    first = sync_source(env, 4, fetch=lambda url: FEED, now=moment)

    assert first == {"created": 3, "updated": 1, "deleted": 0}
    assert _names(env, 4) == {
        "simple-1": "Planning",
        "allday-1": "Offsite",
        "series-1": "Standup",
        "series-1#20261111T090000Z": "Standup moved",
    }
    stored = env.tables["calendar.event"]
    assert stored[1]["name"] == "By hand"
    assert stored[2]["name"] == "Other feed"
    series_id = next(
        record_id
        for record_id, row in stored.items()
        if row.get("external_uid") == "series-1" and row.get("source_id") == 4
    )
    series = stored[series_id]
    assert series["user_id"] == 7
    assert series["rrule"] is not None and "FREQ=WEEKLY" in series["rrule"]
    exception = next(
        row for row in stored.values() if row.get("external_uid") == "series-1#20261111T090000Z"
    )
    assert series_id == 3
    assert exception["series_id"] == series_id
    assert exception["recurrence_origin"] == datetime(2026, 11, 11, 9, 0)
    assert exception["user_id"] is None
    assert exception["group_id"] is None
    allday = next(row for row in stored.values() if row.get("external_uid") == "allday-1")
    assert allday["all_day"] is True
    assert allday["date_stop"] == datetime(2026, 11, 12, 0, 0)
    assert env.tables["calendar.source"][4]["last_sync"] == moment
    assert env.tables["calendar.source"][4]["last_error"] is None

    shorter = FEED.replace(
        """BEGIN:VEVENT
UID:simple-1
SUMMARY:Planning
DTSTART:20261109T090000Z
DTEND:20261109T100000Z
DESCRIPTION:Hello\\, world
LOCATION:Room A
END:VEVENT
""",
        "",
    ).replace("SUMMARY:Standup\n", "SUMMARY:Standup renamed\n", 1)
    second = sync_source(env, 4, fetch=lambda url: shorter, now=moment)
    assert second == {"created": 0, "updated": 3, "deleted": 1}
    assert "simple-1" not in _names(env, 4)
    assert _names(env, 4)["series-1"] == "Standup renamed"
    assert stored[1]["name"] == "By hand"


def test_sync_records_last_error_and_does_not_touch_events() -> None:
    env = _env_with_source()

    def fail(url: str) -> bytes:
        raise ValidationError("Calendar download failed.")

    with pytest.raises(ValidationError, match="download failed"):
        sync_source(env, 4, fetch=fail)
    assert list(env.tables["calendar.event"]) == [1, 2, 3]
    assert env.tables["calendar.source"][4]["last_error"] == "Calendar download failed."
    assert env.tables["calendar.source"][4]["last_sync"] is None

    orphan = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:missing-master
SUMMARY:Moved
DTSTART:20261111T110000Z
RECURRENCE-ID:20261111T090000Z
END:VEVENT
END:VCALENDAR
"""
    with pytest.raises(ValidationError, match="no series"):
        sync_source(env, 4, fetch=lambda url: orphan)
    assert list(env.tables["calendar.event"]) == [1, 2, 3]
    assert "no series" in env.tables["calendar.source"][4]["last_error"]


def test_sync_requires_a_source() -> None:
    env = _Env()
    with pytest.raises(MissingError, match="does not exist"):
        sync_source(env, 4, fetch=lambda url: FEED)
    assert env.tables["calendar.source"] == {}


class _AuthEnv:
    def sudo(self) -> _AuthEnv:
        return self

    def __getitem__(self, name: str) -> _AuthEnv:
        return self

    def browse(self, uid: int) -> _AuthEnv:
        return self

    def exists(self) -> _AuthEnv:
        return self

    def read(self, fields: list[str]) -> list[dict[str, Any]]:
        return [{"is_active": True}]


def test_sync_route_and_http_contract() -> None:
    route_registry.unregister_module("calendar")
    _import_controller_modules("calendar")
    route = route_registry.get("calendar.sources.sync")
    assert route.path == "calendar/sources/<int:source_id>/sync/"
    assert route.methods == ("POST",)
    assert route.module == "calendar"
    route_registry.unregister_module("calendar")

    factory = APIRequestFactory()
    anonymous = factory.post("/api/calendar/sources/4/sync/")
    anonymous.session = SessionStore()
    denied = CalendarSourceSyncView.as_view()(anonymous, source_id=4)
    assert denied.status_code == status.HTTP_401_UNAUTHORIZED

    request = factory.post("/api/calendar/sources/4/sync/")
    request.session = SessionStore()
    login_user(request, 1)
    with (
        patch("alycante.http.views.get_env", return_value=_AuthEnv()),
        patch(
            "alycante.addons.calendar.controllers.sync.get_env",
            return_value=_AuthEnv(),
        ),
        patch(
            "alycante.addons.calendar.controllers.sync.sync_source",
            return_value={"created": 1, "updated": 0, "deleted": 2},
        ) as sync,
    ):
        response = CalendarSourceSyncView.as_view()(request, source_id=4)
    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"created": 1, "updated": 0, "deleted": 2}
    assert sync.call_args.args[1] == 4

    missing = factory.post("/api/calendar/sources/9/sync/")
    missing.session = SessionStore()
    login_user(missing, 1)
    with (
        patch("alycante.http.views.get_env", return_value=_AuthEnv()),
        patch(
            "alycante.addons.calendar.controllers.sync.get_env",
            return_value=_AuthEnv(),
        ),
        patch(
            "alycante.addons.calendar.controllers.sync.sync_source",
            side_effect=MissingError("Calendar source does not exist."),
        ),
    ):
        not_found = CalendarSourceSyncView.as_view()(missing, source_id=9)
    assert not_found.status_code == status.HTTP_404_NOT_FOUND

    failed = factory.post("/api/calendar/sources/4/sync/")
    failed.session = SessionStore()
    login_user(failed, 1)
    with (
        patch("alycante.http.views.get_env", return_value=_AuthEnv()),
        patch(
            "alycante.addons.calendar.controllers.sync.get_env",
            return_value=_AuthEnv(),
        ),
        patch(
            "alycante.addons.calendar.controllers.sync.sync_source",
            side_effect=ValidationError("Calendar URL resolves to a blocked address."),
        ),
    ):
        rejected = CalendarSourceSyncView.as_view()(failed, source_id=4)
    assert rejected.status_code == status.HTTP_400_BAD_REQUEST
    assert rejected.data["error"] == "Calendar URL resolves to a blocked address."
