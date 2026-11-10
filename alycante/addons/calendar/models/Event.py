from __future__ import annotations

from datetime import datetime
from typing import Any

from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields
from alycante.orm.access import and_domains

from .occurrences import (
    CalendarEvent,
    OccurrenceExpansionError,
    as_utc,
    occurrences_in_window,
)
from .rrule import (
    FREQ_BY_KEY,
    build_rrule,
    canonical_byday,
    normalize_rrule,
    parse_structured_rrule,
    rrule_is_structured,
)

STRUCTURED_FIELDS = ("freq", "interval", "byday", "until", "count")
_SYNC_FLAG = "calendar_skip_rrule_sync"
_OCCURRENCE_FIELDS = (
    "id",
    "name",
    "date_start",
    "date_stop",
    "all_day",
    "rrule",
    "exdates",
    "series_id",
    "recurrence_origin",
    "event_type_id",
    "location",
)


class Event(Model):
    _name = "calendar.event"
    _description = "Calendar Event"
    _order = "date_start, id"

    name = fields.Char(required=True, string="Name")
    event_type_id = fields.Many2One(
        "calendar.event.type",
        ondelete="set null",
        index=True,
        string="Event Type",
    )
    date_start = fields.Datetime(required=True, index=True, string="Start")
    date_stop = fields.Datetime(index=True, string="End")
    all_day = fields.Boolean(default=False, string="All Day")
    description = fields.Text(string="Description")
    location = fields.Char(string="Location")
    freq = fields.Selection(
        [
            ("daily", "Daily"),
            ("weekly", "Weekly"),
            ("monthly", "Monthly"),
            ("yearly", "Yearly"),
        ],
        string="Frequency",
    )
    interval = fields.Integer(default=1, string="Interval")
    byday = fields.Char(string="Weekdays")
    until = fields.Datetime(string="Until")
    count = fields.Integer(string="Count")
    rrule = fields.Char(string="Recurrence Rule")
    exdates = fields.Text(string="Excluded Dates")
    series_id = fields.Many2One(
        "calendar.event",
        ondelete="cascade",
        index=True,
        string="Series",
    )
    recurrence_origin = fields.Datetime(string="Replaced Occurrence")
    source_id = fields.Many2One(
        "calendar.source",
        ondelete="cascade",
        index=True,
        string="Source",
    )
    external_uid = fields.Char(index=True, string="External UID")
    exception_ids = fields.One2Many(
        "calendar.event",
        inverse="series_id",
        string="Exceptions",
    )

    def create(self, vals: dict[str, Any]) -> Any:
        vals = dict(vals)
        type(self)._prepare_create_vals(self.env, vals)
        return super().create(vals)

    @classmethod
    def _check_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        watched = (
            *STRUCTURED_FIELDS,
            "rrule",
            "date_start",
            "date_stop",
            "series_id",
            "recurrence_origin",
            "source_id",
            "external_uid",
        )
        if not any(key in vals for key in watched):
            return
        rows = recordset.read(list(watched))
        seen_uids: set[tuple[int, str]] = set()
        for row in rows:
            merged = dict(row)
            merged.update(vals)
            cls._validate_row(
                recordset.env,
                merged,
                record_id=int(row["id"]),
                exclude_ids=list(recordset.ids),
                seen_uids=seen_uids,
            )

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if recordset.env.context.get(_SYNC_FLAG):
            return
        rows = recordset.read([*STRUCTURED_FIELDS, "rrule", "id"])
        model = recordset.env.with_context(**{_SYNC_FLAG: True})[cls._name]
        for row in rows:
            update = cls._sync_update(row, vals)
            if update:
                model.browse(int(row["id"])).write(update)

    @classmethod
    def _prepare_create_vals(cls, env: Any, vals: dict[str, Any]) -> None:
        cls._apply_recurrence_on_create(vals)
        cls._validate_row(
            env,
            vals,
            record_id=None,
            exclude_ids=[],
            seen_uids=set(),
        )

    @classmethod
    def _apply_recurrence_on_create(cls, vals: dict[str, Any]) -> None:
        if "rrule" in vals:
            vals["rrule"] = normalize_rrule(vals.get("rrule"))
        if "rrule" in vals and not rrule_is_structured(vals.get("rrule")):
            for key in STRUCTURED_FIELDS:
                vals[key] = None
            return
        if "rrule" in vals and not any(key in vals for key in STRUCTURED_FIELDS):
            parsed = parse_structured_rrule(vals.get("rrule"))
            if parsed:
                vals.update(parsed)
                vals["byday"] = _byday_or_error(vals.get("byday"))
                vals["rrule"] = _built_rrule(vals)
            return
        if not any(key in vals for key in STRUCTURED_FIELDS):
            return
        inputs = _inputs_from_mapping(vals)
        _validate_structured(**inputs)
        for key in STRUCTURED_FIELDS:
            if key in vals:
                vals[key] = inputs[key]
        vals["rrule"] = build_rrule(**inputs)

    @classmethod
    def _validate_row(
        cls,
        env: Any,
        row: dict[str, Any],
        *,
        record_id: int | None,
        exclude_ids: list[int],
        seen_uids: set[tuple[int, str]],
    ) -> None:
        start = _convert(cls, "date_start", row.get("date_start"))
        stop = _convert(cls, "date_stop", row.get("date_stop"))
        if start and stop and stop < start:
            raise ValidationError(_("End must not precede start."))

        custom = "rrule" in row and not rrule_is_structured(row.get("rrule"))
        if not custom:
            inputs = _inputs_from_mapping(row)
            _validate_structured(**inputs)

        series_id = _as_id(row.get("series_id"))
        origin = _convert(cls, "recurrence_origin", row.get("recurrence_origin"))
        if series_id and origin is None:
            raise ValidationError(
                _("An exception requires the occurrence it replaces.")
            )
        if origin is not None and not series_id:
            raise ValidationError(_("An exception must belong to a series."))
        if series_id and record_id is not None and series_id == record_id:
            raise ValidationError(_("An event cannot be an exception of itself."))
        if series_id:
            _assert_series_master(env, series_id)

        source_id = _as_id(row.get("source_id"))
        external_uid = row.get("external_uid") or None
        if isinstance(external_uid, str):
            external_uid = external_uid.strip() or None
        if source_id and external_uid:
            key = (source_id, str(external_uid))
            if key in seen_uids:
                raise ValidationError(
                    _("Another event from this source already uses this external UID.")
                )
            seen_uids.add(key)
            _assert_external_uid(env, source_id, str(external_uid), exclude_ids)

    @classmethod
    def _sync_update(cls, row: dict[str, Any], vals: dict[str, Any]) -> dict[str, Any]:
        rrule = row.get("rrule")
        explicit_custom = "rrule" in vals and not rrule_is_structured(vals.get("rrule"))
        stored_custom = not rrule_is_structured(rrule)
        if explicit_custom or (stored_custom and "rrule" not in vals):
            return _cleared_structured(row)
        if any(key in vals for key in STRUCTURED_FIELDS):
            inputs = _inputs_from_mapping(row)
            built = build_rrule(**inputs)
            update: dict[str, Any] = {}
            if inputs["byday"] != (row.get("byday") or None):
                update["byday"] = inputs["byday"]
            if built != normalize_rrule(rrule):
                update["rrule"] = built
            return update
        if "rrule" in vals:
            parsed = parse_structured_rrule(rrule)
            if not parsed:
                return _cleared_structured(row)
            update = _diff_structured(row, parsed)
            canonical = build_rrule(
                _as_freq(parsed.get("freq")),
                _as_int(parsed.get("interval")),
                _as_text(parsed.get("byday")),
                _as_datetime(parsed.get("until")),
                _as_int(parsed.get("count")),
            )
            if canonical != normalize_rrule(rrule):
                update["rrule"] = canonical
            return update
        return {}

    @classmethod
    def _calendar_occurrences(
        cls,
        env: Any,
        window_start: Any,
        window_end: Any,
    ) -> list[dict[str, Any]]:
        """Return occurrences of ``calendar.event`` that overlap a UTC window.

        Calculated series slots use the master id. A ``series_id`` row replaces
        the slot identified by ``recurrence_origin``.
        """
        start = _window_bound(window_start)
        end = _window_bound(window_end)
        if end < start:
            raise ValidationError(
                _("The calendar window end must not precede its start.")
            )
        events = [
            _event_from_row(row) for row in _load_occurrence_rows(env, start, end)
        ]
        try:
            found = occurrences_in_window(events, start, end)
        except OccurrenceExpansionError as exc:
            raise _expansion_validation_error(exc) from exc
        return [item.to_dict() for item in found]


def _inputs_from_mapping(row: dict[str, Any]) -> dict[str, Any]:
    freq = row.get("freq") or None
    interval = None
    if "interval" in row and row.get("interval") not in (None, ""):
        interval = _convert(Event, "interval", row.get("interval"))
    until = None
    if row.get("until") not in (None, ""):
        until = _convert(Event, "until", row.get("until"))
    count = None
    if row.get("count") not in (None, ""):
        count = _convert(Event, "count", row.get("count"))
    return {
        "freq": freq,
        "interval": interval,
        "byday": _byday_or_error(row.get("byday")),
        "until": until,
        "count": count,
    }


def _diff_structured(row: dict[str, Any], parsed: dict[str, Any]) -> dict[str, Any]:
    update: dict[str, Any] = {}
    for key, value in parsed.items():
        current = row.get(key)
        if key == "byday":
            current = current or None
        if current != value:
            update[key] = value
    return update


def _as_freq(value: Any) -> str | None:
    if value in (None, ""):
        return None
    return str(value)


def _as_text(value: Any) -> str | None:
    if value in (None, ""):
        return None
    return str(value)


def _as_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def _as_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    raise ValidationError(_("Until must be a date and time."))


def _built_rrule(vals: dict[str, Any]) -> str | None:
    return build_rrule(**_inputs_from_mapping(vals))


def _validate_structured(
    *,
    freq: str | None,
    interval: int | None,
    byday: str | None,
    until: datetime | None,
    count: int | None,
) -> None:
    if freq not in (None, "") and freq not in FREQ_BY_KEY:
        raise ValidationError(
            _("Frequency has an invalid value: %(value)r.") % {"value": freq}
        )
    if interval is not None and int(interval) < 1:
        raise ValidationError(_("Interval must be at least 1."))
    if count is not None and int(count) < 1:
        raise ValidationError(_("Count must be at least 1."))
    if until is not None and count is not None:
        raise ValidationError(
            _("A recurrence rule cannot set both an end date and a count.")
        )
    details = bool(byday) or until is not None or count is not None or (
        interval is not None and int(interval) != 1
    )
    if details and not freq:
        raise ValidationError(
            _("Frequency is required when recurrence details are set.")
        )


def _byday_or_error(value: Any) -> str | None:
    try:
        return canonical_byday(None if value in (None, "") else str(value))
    except ValueError:
        raise ValidationError(
            _(
                "Weekdays must be a comma-separated list of MO, TU, WE, TH, FR, SA, SU."
            )
        ) from None


def _cleared_structured(row: dict[str, Any]) -> dict[str, Any]:
    update: dict[str, Any] = {}
    for key in STRUCTURED_FIELDS:
        if row.get(key) is not None:
            update[key] = None
    return update


def _convert(model: type[Event], field_name: str, value: Any) -> Any:
    if value is None or value == "":
        return None
    return model._fields[field_name].convert(value)


def _as_id(value: Any) -> int | None:
    if value is None or value is False or value == "":
        return None
    if isinstance(value, dict):
        value = value.get("id")
    if value is None or value is False or value == "":
        return None
    return int(value)


def _assert_series_master(env: Any, series_id: int) -> None:
    master = env["calendar.event"].browse(series_id).exists()
    if not master:
        raise ValidationError(_("The series does not exist."))
    rows = master.read(["series_id"])
    if rows and _as_id(rows[0].get("series_id")):
        raise ValidationError(_("An exception cannot target another exception."))


def _assert_external_uid(
    env: Any,
    source_id: int,
    external_uid: str,
    exclude_ids: list[int],
) -> None:
    found = env.sudo()["calendar.event"].search(
        [
            ("source_id", "=", source_id),
            ("external_uid", "=", external_uid),
        ]
    )
    for record in found:
        if int(record.id) not in exclude_ids:
            raise ValidationError(
                _("Another event from this source already uses this external UID.")
            )


def _window_bound(value: Any) -> datetime:
    if value is None or value == "":
        raise ValidationError(_("The calendar window requires a start and an end."))
    try:
        converted = _convert(Event, "date_start", value)
    except (ValidationError, ValueError, TypeError) as exc:
        raise ValidationError(_("Invalid calendar window date.")) from exc
    if not isinstance(converted, datetime):
        raise ValidationError(_("Invalid calendar window date."))
    return as_utc(converted)


def _expansion_validation_error(exc: OccurrenceExpansionError) -> ValidationError:
    code = exc.code
    if code == "window":
        message = _("The calendar window end must not precede its start.")
    elif code == "exdate":
        message = _("Excluded dates must be one date or date-time per line.")
    elif code == "limit":
        message = _("This window contains too many occurrences of a recurring event.")
    else:
        message = _("The recurrence rule is invalid.")
    return ValidationError(message)


def _load_occurrence_rows(
    env: Any,
    window_start: datetime,
    window_end: datetime,
) -> list[dict[str, Any]]:
    model = env[Event._name]
    sql_start = window_start.replace(tzinfo=None)
    sql_end = window_end.replace(tzinfo=None)
    master_rows = list(
        model.search(_master_domain(sql_start, sql_end), order="date_start, id").read(
            list(_OCCURRENCE_FIELDS)
        )
    )
    master_ids = [int(row["id"]) for row in master_rows]
    exception_rows = _search_exceptions(model, master_ids)
    known_exceptions = {int(row["id"]) for row in exception_rows}
    known_masters = set(master_ids)
    missing: list[int] = []
    for row in model.search(
        _moved_exception_domain(sql_start, sql_end),
        order="date_start, id",
    ).read(list(_OCCURRENCE_FIELDS)):
        row_id = int(row["id"])
        if row_id not in known_exceptions:
            exception_rows.append(row)
            known_exceptions.add(row_id)
        series_id = _as_id(row.get("series_id"))
        if series_id and series_id not in known_masters:
            missing.append(series_id)
            known_masters.add(series_id)
    if missing:
        rescued = list(model.browse(missing).exists().read(list(_OCCURRENCE_FIELDS)))
        master_rows.extend(rescued)
        for row in _search_exceptions(model, [int(row["id"]) for row in rescued]):
            if int(row["id"]) not in known_exceptions:
                exception_rows.append(row)
                known_exceptions.add(int(row["id"]))
    return master_rows + exception_rows


def _search_exceptions(model: Any, series_ids: list[int]) -> list[dict[str, Any]]:
    if not series_ids:
        return []
    return list(
        model.search([("series_id", "in", series_ids)], order="id").read(
            list(_OCCURRENCE_FIELDS)
        )
    )


def _master_domain(window_start: datetime, window_end: datetime) -> list[Any]:
    recurring = and_domains(
        [
            ("series_id", "=", None),
            ("rrule", "!=", None),
            ("date_start", "<=", window_end),
        ],
        ["|", ("until", "=", None), ("until", ">=", window_start)],
    )
    simple = and_domains(
        [
            ("series_id", "=", None),
            ("rrule", "=", None),
            ("date_start", "<=", window_end),
        ],
        ["|", ("date_stop", "=", None), ("date_stop", ">=", window_start)],
    )
    return ["|", *recurring, *simple]


def _moved_exception_domain(window_start: datetime, window_end: datetime) -> list[Any]:
    return and_domains(
        [
            ("series_id", "!=", None),
            ("date_start", "<=", window_end),
        ],
        ["|", ("date_stop", "=", None), ("date_stop", ">=", window_start)],
    )


def _event_from_row(row: dict[str, Any]) -> CalendarEvent:
    start = _convert(Event, "date_start", row.get("date_start"))
    if not isinstance(start, datetime):
        raise ValidationError(_("Start is required."))
    location = row.get("location") or None
    return CalendarEvent(
        id=int(row["id"]),
        name=str(row.get("name") or ""),
        date_start=start,
        date_stop=_convert(Event, "date_stop", row.get("date_stop")),
        all_day=bool(row.get("all_day")),
        rrule=row.get("rrule"),
        exdates=row.get("exdates"),
        series_id=_as_id(row.get("series_id")),
        recurrence_origin=_convert(Event, "recurrence_origin", row.get("recurrence_origin")),
        event_type_id=_as_id(row.get("event_type_id")),
        location=None if location is None else str(location),
    )
