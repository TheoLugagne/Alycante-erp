"""Replace a calendar source's events with the events from its ICS URL.

Masters are written before exceptions so ``series_id`` points at the row just
upserted. The next sync writes the same UID again and deletes UIDs that are
no longer in the file. Events with an empty ``source_id`` are never selected.
Imported rows are created unowned, after a permission check, so another
administrator can resync them. ``last_sync`` changes only when the feed was
applied. ``last_error`` keeps the failure message.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from alycante.exceptions import AlycanteError, MissingError, ValidationError
from alycante.i18n import _
from alycante.orm.access import access_enforced, check_access

from .fetch import fetch_ics
from .ics import IcsEvent, IcsFeed, parse_ics

_SOURCE_CHECKS = (
    ("calendar.source", "read"),
    ("calendar.source", "write"),
)
_EVENT_CHECKS = (
    ("calendar.event", "create"),
    ("calendar.event", "write"),
    ("calendar.event", "unlink"),
)
_EVENT_FIELDS = (
    "name",
    "date_start",
    "date_stop",
    "all_day",
    "description",
    "location",
    "rrule",
    "exdates",
    "series_id",
    "recurrence_origin",
    "source_id",
    "external_uid",
)


def sync_source(
    env: Any,
    source_id: int,
    *,
    fetch: Any = fetch_ics,
    now: datetime | None = None,
) -> dict[str, int]:
    """Download ``calendar.source`` *source_id* and upsert its events."""
    _ensure_can_sync(env)
    writer = env.sudo() if callable(getattr(env, "sudo", None)) else env
    try:
        url = _source_url(writer, source_id)
        feed = parse_ics(fetch(url))
        masters, exceptions = _plan(feed)
        result = _apply(writer, int(source_id), masters, exceptions)
    except MissingError:
        raise
    except (ValidationError, AlycanteError) as exc:
        _write_error(writer, source_id, str(exc))
        raise
    except Exception as exc:
        _write_error(writer, source_id, _("Calendar sync failed."))
        raise ValidationError(_("Calendar sync failed.")) from exc
    _write_success(writer, source_id, _moment(now))
    return result


def _ensure_can_sync(env: Any) -> None:
    if not access_enforced(env):
        return
    for model_name, operation in (*_SOURCE_CHECKS, *_EVENT_CHECKS):
        check_access(env, model_name, operation)


def _source_url(env: Any, source_id: int) -> str:
    source = env["calendar.source"].browse(int(source_id)).exists()
    if not source:
        raise MissingError(_("Calendar source does not exist."))
    rows = source.read(["url"])
    if not rows:
        raise MissingError(_("Calendar source does not exist."))
    url = rows[0].get("url")
    if not isinstance(url, str) or not url.strip():
        raise ValidationError(_("Calendar URL is missing."))
    return url.strip()


def _plan(feed: IcsFeed) -> tuple[list[IcsEvent], list[IcsEvent]]:
    masters: dict[str, IcsEvent] = {}
    exceptions: dict[str, IcsEvent] = {}
    for event in feed.events:
        if event.recurrence_origin is None:
            masters[event.uid] = event
        else:
            exceptions[event.external_uid] = event
    planned_exceptions: list[IcsEvent] = []
    for event in exceptions.values():
        if event.uid in masters:
            planned_exceptions.append(event)
            continue
        if event.uid in feed.cancelled_uids:
            continue
        raise ValidationError(_("A calendar exception has no series in this feed."))
    return list(masters.values()), planned_exceptions


def _apply(
    env: Any,
    source_id: int,
    masters: list[IcsEvent],
    exceptions: list[IcsEvent],
) -> dict[str, int]:
    by_uid, blank_ids = _existing(env, source_id)
    created = 0
    updated = 0
    used: set[int] = set()

    def upsert(event: IcsEvent, series_id: int | None) -> int:
        nonlocal created, updated
        ids = by_uid.get(event.external_uid, [])
        vals = _vals(event, source_id, series_id)
        if ids:
            env["calendar.event"].browse(ids[0]).write(vals)
            updated += 1
            used.add(ids[0])
            return ids[0]
        record = env["calendar.event"].create({**vals, "user_id": None, "group_id": None})
        record_id = int(record.id)
        by_uid[event.external_uid] = [record_id]
        created += 1
        used.add(record_id)
        return record_id

    master_ids: dict[str, int] = {}
    for event in masters:
        master_ids[event.uid] = upsert(event, None)
    for event in exceptions:
        upsert(event, master_ids[event.uid])

    stale = [row_id for ids in by_uid.values() for row_id in ids if row_id not in used]
    stale.extend(blank_ids)
    if stale:
        env["calendar.event"].browse(stale).unlink()
    return {"created": created, "updated": updated, "deleted": len(stale)}


def _existing(env: Any, source_id: int) -> tuple[dict[str, list[int]], list[int]]:
    rows = env["calendar.event"].search([("source_id", "=", source_id)]).read(
        ["id", "external_uid"]
    )
    by_uid: dict[str, list[int]] = {}
    blank: list[int] = []
    for row in rows:
        uid = row.get("external_uid")
        if isinstance(uid, str):
            uid = uid.strip() or None
        else:
            uid = None
        if uid is None:
            blank.append(int(row["id"]))
            continue
        by_uid.setdefault(uid, []).append(int(row["id"]))
    return by_uid, blank


def _vals(event: IcsEvent, source_id: int, series_id: int | None) -> dict[str, Any]:
    values = {
        "name": event.name,
        "date_start": event.date_start,
        "date_stop": event.date_stop,
        "all_day": event.all_day,
        "description": event.description,
        "location": event.location,
        "rrule": event.rrule,
        "exdates": event.exdates,
        "series_id": series_id,
        "recurrence_origin": event.recurrence_origin,
        "source_id": source_id,
        "external_uid": event.external_uid,
    }
    return {key: values[key] for key in _EVENT_FIELDS}


def _write_success(env: Any, source_id: int, moment: datetime) -> None:
    env["calendar.source"].browse(int(source_id)).write(
        {"last_sync": moment, "last_error": None}
    )


def _write_error(env: Any, source_id: int, message: str) -> None:
    env["calendar.source"].browse(int(source_id)).write({"last_error": message})


def _moment(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    if now.tzinfo is not None:
        now = now.astimezone(timezone.utc).replace(tzinfo=None)
    return now.replace(microsecond=0)
