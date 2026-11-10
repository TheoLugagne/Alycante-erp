# Calendar Occurrence Expansion

## Purpose & Scope

This guide documents how a stored `calendar.event` series becomes the spans that overlap a visible window. Occurrences are calculated, not written. The pure helper is `occurrences_in_window()` in `models/occurrences.py`. `calendar.event._calendar_occurrences()` loads the rows and applies that helper. `GET /api/calendar/events/occurrences/?start=&end=` is the HTTP contract. An imported feed writes the same `rrule`, `exdates`, and exception rows; that download is documented in [`./ics-sync.md`](./ics-sync.md).

## Key Files & Symbols

- `alycante/addons/calendar/models/occurrences.py` — `CalendarEvent`, `Occurrence`, `occurrences_in_window()`, `as_utc()`, `OccurrenceExpansionError`, `MAX_OCCURRENCES` (1000). Uses `dateutil.rrule.rrulestr`. No database.
- `alycante/addons/calendar/models/Event.py` — `Event._calendar_occurrences(env, window_start, window_end)`, `_master_domain()`, `_moved_exception_domain()`.
- `alycante/addons/calendar/controllers/occurrences.py` — `CalendarOccurrencesView` at `calendar/events/occurrences/`.
- `tests/test_calendar_occurrences.py` — Window, `UNTIL`, `COUNT`, `EXDATE`, exception replacement, all-day duration, domain SQL, and the HTTP contract. No PostgreSQL.

## Architecture & Data Flow

`rrule` on the master is the string `dateutil` expands. Structured fields rebuild that string on create and write ([`./models.md`](./models.md)); a richer rule such as `BYSETPOS` is expanded as stored.

1. **Load.** Masters are events with an empty `series_id` whose `date_start` is at or before the window end. A row with an empty `rrule` must also overlap the window (`date_stop` empty or `date_stop >= window start`). A row with an `rrule` must still be open (`until` empty or `until >= window start`). Exceptions whose own span overlaps the window are loaded even when the master's `until` is already past, and their master is loaded with them. That SQL predicate is inclusive. The helper then applies the half-open rule below, so a span that only touches the window start is loaded and dropped.
2. **Expand.** A simple event contributes its stored span when that span overlaps the window. A series is unfolded from `date_start` with `rrulestr`. The search starts `date_stop - date_start` before the window so a span that begins earlier and ends inside is kept. Each generated start lasts that same duration. A missing `date_stop` is a point at `date_start`.
3. **Exclusions.** `exdates` is one value per line. A calendar date (`2026-11-11` or `20261111`) drops every generated start on that UTC date. A date-time drops the matching UTC instant. Blank lines are ignored.
4. **Exceptions.** A row with `series_id` and `recurrence_origin` replaces the generated start equal to that origin. The visible span is the exception's own `date_start` / `date_stop`. If the exception was moved outside the window, the original slot is omitted. If it was moved into the window from a start the current window did not generate, the exception is still shown. Two exceptions for the same origin keep the lower id. An `exdate` on that start does not hide the exception.
5. **Identity.** A calculated slot has `computed: true` and `id` equal to the master. Opening it opens the series. `occurrence_start` is the generated start. An exception has `computed: false`, its own `id`, and `occurrence_start` equal to `recurrence_origin`.

Naive datetimes are UTC. Aware datetimes are converted to UTC and truncated to seconds. A date-only `UNTIL` is treated as the end of that UTC day (`T235959Z`) so the day's timed occurrence is included. A date-time `UNTIL` without `Z` is read as UTC, which is what `dateutil` requires when `DTSTART` is timezone-aware.

Overlap is half-open when the event has a positive duration: the span overlaps when `date_start <= window end` and `date_stop > window start`. An all-day event stores the exclusive iCal end (`Monday 00:00` through `Tuesday 00:00` is Monday) and that exclusive end is copied onto every occurrence. A point event overlaps when its start lies inside the window.

`_calendar_occurrences` returns dicts of UTC datetimes. The controller serializes those instants as `YYYY-MM-DDTHH:MM:SSZ`. Read access is the normal `search` check on `calendar.event`.

## Invariants & Gotchas

- **Calculated slots are not rows.** Nothing in the expansion is inserted. The next window is calculated again.
- **`computed` slots are not moved by patching that start.** `id` is the series. An exception is a stored row and keeps its own id.
- **Cap.** More than 1000 generated starts for one series in the search range raises `ValidationError`. Pass a shorter window.
- **`DTSTART` that misses `BYDAY` is not forced in.** `dateutil` emits the first start that matches the rule.
- **Call the hook on the model class.** `Event._calendar_occurrences(env, start, end)`. A recordset does not expose the method.
- **Other models.** A calendar page whose model does not define `_calendar_occurrences` keeps the overlap domain. Only `calendar.event` has the method and the occurrences route today.
- **The grid calls this route for `calendar.event`.** `ModelCalendarPage` requests `GET /api/calendar/events/occurrences/?start=&end=` for the visible month, week, or day. The `end` instant is one second before the next window so a span that only touches the boundary stays out. Other models keep the overlap domain. See [`../pages-and-views/calendar-views.md`](../pages-and-views/calendar-views.md).

## How to Extend or Modify

- **Change overlap, exclusions, or exception replacement:** edit `occurrences_in_window()` and extend `tests/test_calendar_occurrences.py`. Do not open a database.
- **Change which rows are loaded:** edit `_master_domain()` / `_moved_exception_domain()` and the scripted `search` test. `parse_domain()` checks the SQL without PostgreSQL.
- **Add the hook to another model:** define `_calendar_occurrences(env, window_start, window_end)` on that model class. The calendar event route stays specific to `calendar.event`.
