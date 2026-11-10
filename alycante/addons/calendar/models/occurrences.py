"""Expand calendar events into the occurrences that overlap a window.

The helper is pure: it does not touch the database. A simple event contributes
its stored span. A series is unfolded with ``dateutil.rrule`` between the
window bounds. ``exdates`` drops a generated start. A row that points at the
series with ``recurrence_origin`` replaces that start, including when the
replacement was moved outside the window.

Dates are normalized to UTC. An all-day stop is the exclusive iCal end, so
each occurrence lasts ``date_stop - date_start`` and the stop instant is kept.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from dateutil.rrule import rrulestr

from .rrule import normalize_rrule

MAX_OCCURRENCES = 1000

_DATE_ONLY = re.compile(r"\d{8}|\d{4}-\d{2}-\d{2}")
_COMPACT_DATETIME = re.compile(r"\d{8}T\d{6}Z?")
_UNTIL_PART = re.compile(r"UNTIL=([^;]+)", re.IGNORECASE)


class OccurrenceExpansionError(ValueError):
    """Raised when a window, rule, exclusion list, or cap cannot be expanded."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class CalendarEvent:
    """One stored event, detached from the ORM."""

    id: int
    name: str
    date_start: datetime
    date_stop: datetime | None = None
    all_day: bool = False
    rrule: str | None = None
    exdates: str | None = None
    series_id: int | None = None
    recurrence_origin: datetime | None = None
    event_type_id: int | None = None
    location: str | None = None


@dataclass(frozen=True)
class Occurrence:
    """One visible span. ``computed`` spans open the series (``id`` is the master)."""

    id: int
    occurrence_start: datetime
    date_start: datetime
    date_stop: datetime | None
    computed: bool
    name: str
    all_day: bool
    event_type_id: int | None
    location: str | None
    series_id: int | None
    recurrence_origin: datetime | None
    rrule: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class _Exdate:
    instant: datetime | None = None
    day: date | None = None


def as_utc(value: datetime) -> datetime:
    """Return *value* as a UTC datetime truncated to seconds."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.replace(microsecond=0)


def occurrences_in_window(
    events: list[CalendarEvent] | tuple[CalendarEvent, ...],
    window_start: datetime,
    window_end: datetime,
    *,
    limit: int = MAX_OCCURRENCES,
) -> list[Occurrence]:
    """Return occurrences that overlap ``[window_start, window_end]``."""
    start = as_utc(window_start)
    end = as_utc(window_end)
    if end < start:
        raise OccurrenceExpansionError("window")

    unique: dict[int, CalendarEvent] = {}
    for event in events:
        unique.setdefault(int(event.id), _normalize_event(event))
    masters = [event for event in unique.values() if event.series_id is None]
    replacements: dict[int, dict[datetime, CalendarEvent]] = {}
    for event in unique.values():
        if event.series_id is None or event.recurrence_origin is None:
            continue
        replacements.setdefault(event.series_id, {})
        slot = replacements[event.series_id]
        current = slot.get(event.recurrence_origin)
        if current is None or event.id < current.id:
            slot[event.recurrence_origin] = event

    found: list[Occurrence] = []
    consumed: set[int] = set()
    for master in masters:
        if not master.rrule:
            if _overlaps(master.date_start, master.date_stop, start, end):
                found.append(_stored(master))
            continue
        found.extend(
            _expand_series(
                master,
                replacements.get(master.id, {}),
                start,
                end,
                consumed,
                limit,
            )
        )

    for event in unique.values():
        if event.id in consumed or event.series_id is None:
            continue
        if _overlaps(event.date_start, event.date_stop, start, end):
            found.append(_stored(event))

    found.sort(key=lambda item: (item.date_start, item.occurrence_start, item.id))
    return found


def _expand_series(
    master: CalendarEvent,
    replacements: dict[datetime, CalendarEvent],
    window_start: datetime,
    window_end: datetime,
    consumed: set[int],
    limit: int,
) -> list[Occurrence]:
    duration = _duration(master.date_start, master.date_stop)
    search_from = window_start - duration
    starts = _occurrence_starts(
        master.date_start,
        master.rrule or "",
        search_from,
        window_end,
        limit,
    )
    excluded = _parse_exdates(master.exdates)
    spans: list[Occurrence] = []
    for slot_start in starts:
        replacement = replacements.get(slot_start)
        if replacement is not None:
            consumed.add(replacement.id)
            if _overlaps(replacement.date_start, replacement.date_stop, window_start, window_end):
                spans.append(_stored(replacement))
            continue
        if _is_excluded(slot_start, excluded):
            continue
        slot_stop = slot_start + duration if master.date_stop is not None else None
        if _overlaps(slot_start, slot_stop, window_start, window_end):
            spans.append(_computed(master, slot_start, slot_stop))
    return spans


def _occurrence_starts(
    anchor: datetime,
    rule: str,
    search_from: datetime,
    search_until: datetime,
    limit: int,
) -> list[datetime]:
    prepared = _prepare_rule(rule)
    try:
        parsed = rrulestr(prepared, dtstart=anchor)
        starts: list[datetime] = []
        for raw in parsed.xafter(search_from, inc=True):
            current = as_utc(raw)
            if current > search_until:
                break
            starts.append(current)
            if len(starts) > limit:
                raise OccurrenceExpansionError("limit")
    except OccurrenceExpansionError:
        raise
    except (ValueError, TypeError) as exc:
        raise OccurrenceExpansionError("rule") from exc
    return starts


def _prepare_rule(value: str) -> str:
    text = normalize_rrule(value)
    if not text:
        raise OccurrenceExpansionError("rule")

    def repl(match: re.Match[str]) -> str:
        raw = match.group(1).strip().upper()
        if re.fullmatch(r"\d{8}", raw):
            return f"UNTIL={raw}T235959Z"
        if re.fullmatch(r"\d{8}T\d{6}", raw):
            return f"UNTIL={raw}Z"
        return f"UNTIL={raw}"

    return _UNTIL_PART.sub(repl, text)


def _parse_exdates(value: str | None) -> tuple[_Exdate, ...]:
    if value is None or not str(value).strip():
        return ()
    parsed: list[_Exdate] = []
    for line in str(value).splitlines():
        text = line.strip()
        if text:
            parsed.append(_parse_exdate_line(text))
    return tuple(parsed)


def _parse_exdate_line(text: str) -> _Exdate:
    if _DATE_ONLY.fullmatch(text):
        try:
            if len(text) == 8:
                day = datetime.strptime(text, "%Y%m%d").date()
            else:
                day = date.fromisoformat(text)
        except ValueError as exc:
            raise OccurrenceExpansionError("exdate") from exc
        return _Exdate(day=day)
    compact = text.upper()
    if _COMPACT_DATETIME.fullmatch(compact):
        stamp = compact[:-1] if compact.endswith("Z") else compact
        try:
            parsed = datetime.strptime(stamp, "%Y%m%dT%H%M%S")
        except ValueError as exc:
            raise OccurrenceExpansionError("exdate") from exc
        return _Exdate(instant=parsed.replace(tzinfo=timezone.utc))
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise OccurrenceExpansionError("exdate") from exc
    return _Exdate(instant=as_utc(parsed))


def _is_excluded(start: datetime, exdates: tuple[_Exdate, ...]) -> bool:
    for item in exdates:
        if item.instant is not None and item.instant == start:
            return True
        if item.day is not None and item.day == start.date():
            return True
    return False


def _normalize_event(event: CalendarEvent) -> CalendarEvent:
    start = event.date_start
    if not isinstance(start, datetime):
        raise OccurrenceExpansionError("rule")
    return CalendarEvent(
        id=int(event.id),
        name=str(event.name or ""),
        date_start=as_utc(start),
        date_stop=as_utc(event.date_stop) if event.date_stop is not None else None,
        all_day=bool(event.all_day),
        rrule=normalize_rrule(event.rrule),
        exdates=event.exdates,
        series_id=int(event.series_id) if event.series_id else None,
        recurrence_origin=(
            as_utc(event.recurrence_origin) if event.recurrence_origin is not None else None
        ),
        event_type_id=int(event.event_type_id) if event.event_type_id else None,
        location=event.location or None,
    )


def _stored(event: CalendarEvent) -> Occurrence:
    start = event.date_start
    origin = event.recurrence_origin
    return Occurrence(
        id=event.id,
        occurrence_start=origin or start,
        date_start=start,
        date_stop=event.date_stop,
        computed=False,
        name=event.name,
        all_day=event.all_day,
        event_type_id=event.event_type_id,
        location=event.location,
        series_id=event.series_id,
        recurrence_origin=origin,
        rrule=event.rrule,
    )


def _computed(master: CalendarEvent, start: datetime, stop: datetime | None) -> Occurrence:
    return Occurrence(
        id=master.id,
        occurrence_start=start,
        date_start=start,
        date_stop=stop,
        computed=True,
        name=master.name,
        all_day=master.all_day,
        event_type_id=master.event_type_id,
        location=master.location,
        series_id=None,
        recurrence_origin=None,
        rrule=master.rrule,
    )


def _duration(start: datetime, stop: datetime | None) -> timedelta:
    if stop is None or stop <= start:
        return timedelta(0)
    return stop - start


def _overlaps(
    start: datetime,
    stop: datetime | None,
    window_start: datetime,
    window_end: datetime,
) -> bool:
    if start > window_end:
        return False
    if stop is None or stop <= start:
        return start >= window_start
    return stop > window_start
