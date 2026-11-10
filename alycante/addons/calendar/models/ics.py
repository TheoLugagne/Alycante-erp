"""Parse an iCalendar document into calendar event values.

The helper does not download a URL and does not touch the database. A
``VEVENT`` without ``RECURRENCE-ID`` is a master. ``UID`` is its external id.
A ``RECURRENCE-ID`` row is an exception of that same UID; its external id is
``uid#YYYYMMDDTHHMMSSZ`` so a later sync can find the same row. ``EXDATE``
values are one per line, in the form the occurrence expander already reads.
Dates are stored as naive UTC. An all-day stop stays the exclusive iCalendar
end. ``STATUS:CANCELLED`` is omitted and reported so the sync can delete it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from icalendar import Calendar

from alycante.exceptions import ValidationError
from alycante.i18n import _

from .occurrences import as_utc
from .rrule import normalize_rrule


@dataclass(frozen=True)
class IcsEvent:
    """One ``VEVENT`` ready to upsert on ``calendar.event``."""

    uid: str
    external_uid: str
    name: str
    date_start: datetime
    date_stop: datetime | None
    all_day: bool
    description: str | None
    location: str | None
    rrule: str | None
    exdates: str | None
    recurrence_origin: datetime | None


@dataclass(frozen=True)
class IcsFeed:
    """Events to keep, plus UIDs whose master was cancelled in this file."""

    events: tuple[IcsEvent, ...]
    cancelled_uids: frozenset[str]


def parse_ics(payload: bytes | str) -> IcsFeed:
    """Return the events in *payload*. Raise ``ValidationError`` when it is unusable."""
    raw = payload.encode("utf-8") if isinstance(payload, str) else payload
    if not raw or not raw.strip():
        raise ValidationError(_("Calendar feed is not valid iCalendar data."))
    try:
        calendar = Calendar.from_ical(raw)
    except (ValueError, TypeError) as exc:
        raise ValidationError(_("Calendar feed is not valid iCalendar data.")) from exc
    if not hasattr(calendar, "walk"):
        raise ValidationError(_("Calendar feed is not valid iCalendar data."))

    events: list[IcsEvent] = []
    cancelled: set[str] = set()
    for component in calendar.walk("VEVENT"):
        event = _event_from_component(component, cancelled)
        if event is not None:
            events.append(event)
    return IcsFeed(events=tuple(events), cancelled_uids=frozenset(cancelled))


def _event_from_component(component: Any, cancelled: set[str]) -> IcsEvent | None:
    uid = _text(getattr(component, "uid", None))
    if not uid:
        raise ValidationError(_("A calendar event is missing a unique identifier."))
    status = str(getattr(component, "status", "") or "").strip().upper()
    if status == "CANCELLED":
        cancelled.add(uid)
        return None

    try:
        start = component.start
        end = component.end
    except (AttributeError, ValueError, TypeError, KeyError) as exc:
        raise ValidationError(_("A calendar event has an invalid time.")) from exc
    if start is None:
        raise ValidationError(_("A calendar event is missing a start."))

    all_day = isinstance(start, date) and not isinstance(start, datetime)
    date_start, date_stop = _bounds(start, end, all_day)
    origin = _recurrence_origin(component)
    external_uid = uid if origin is None else f"{uid}#{_stamp(origin)}"
    return IcsEvent(
        uid=uid,
        external_uid=external_uid,
        name=_text(getattr(component, "summary", None)) or uid,
        date_start=date_start,
        date_stop=date_stop,
        all_day=all_day,
        description=_text(getattr(component, "description", None)),
        location=_text(getattr(component, "location", None)),
        rrule=_rrule(component),
        exdates=_exdates(getattr(component, "exdates", ()) or ()),
        recurrence_origin=origin,
    )


def _bounds(start: date, end: date | None, all_day: bool) -> tuple[datetime, datetime | None]:
    if all_day:
        date_start = datetime(start.year, start.month, start.day)
        if isinstance(end, datetime):
            date_stop = _naive_utc(end)
        elif isinstance(end, date):
            date_stop = datetime(end.year, end.month, end.day)
        else:
            date_stop = date_start + timedelta(days=1)
    else:
        if not isinstance(start, datetime):
            raise ValidationError(_("A calendar event has an invalid time."))
        date_start = _naive_utc(start)
        if isinstance(end, datetime):
            date_stop = _naive_utc(end)
        elif isinstance(end, date):
            date_stop = datetime(end.year, end.month, end.day)
        else:
            date_stop = date_start
    if date_stop < date_start:
        raise ValidationError(_("End must not precede start."))
    return date_start, date_stop


def _recurrence_origin(component: Any) -> datetime | None:
    raw = component.get("RECURRENCE-ID") if hasattr(component, "get") else None
    if raw is None:
        return None
    value = getattr(raw, "dt", raw)
    if isinstance(value, datetime):
        return _naive_utc(value)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    raise ValidationError(_("A calendar event has an invalid time."))


def _rrule(component: Any) -> str | None:
    rules = list(getattr(component, "rrules", ()) or ())
    if not rules:
        return None
    raw = rules[0].to_ical()
    text = raw.decode("ascii") if isinstance(raw, bytes) else str(raw)
    return normalize_rrule(text)


def _exdates(values: Any) -> str | None:
    lines: list[str] = []
    seen: set[str] = set()
    for value in values:
        if isinstance(value, datetime):
            line = _stamp(_naive_utc(value))
        elif isinstance(value, date):
            line = value.strftime("%Y%m%d")
        else:
            continue
        if line in seen:
            continue
        seen.add(line)
        lines.append(line)
    if not lines:
        return None
    return "\n".join(lines)


def _naive_utc(value: datetime) -> datetime:
    return as_utc(value).replace(tzinfo=None)


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%SZ")


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    return text or None
