# Calendar Models, Permissions, and Pages

## Purpose & Scope

This guide documents the three `calendar.*` models, how structured recurrence fields rebuild `rrule` on create and write, the Administration / Internal access rules, and the list, form, and calendar pages. Occurrence expansion is documented in [`./occurrences.md`](./occurrences.md). Importing an ICS URL is documented in [`./ics-sync.md`](./ics-sync.md).

## Key Files & Symbols

- `alycante/addons/calendar/models/__init__.py` — Imports `EventType` and `Source` before `Event` so foreign keys can be created in registration order.
- `alycante/addons/calendar/models/rrule.py` — `build_rrule()`, `parse_structured_rrule()`, `rrule_is_structured()`, `canonical_byday()`, `normalize_rrule()`. No database and no `dateutil`.
- `alycante/addons/calendar/models/occurrences.py` — Pure window expansion (`occurrences_in_window()`). See [`./occurrences.md`](./occurrences.md).
- `alycante/addons/calendar/models/Event.py` — `calendar.event`. `create()` writes the computed `rrule`. `_check_write()` validates the merged row. `_on_write()` applies the follow-up under `env.context["calendar_skip_rrule_sync"]`.
- `alycante/addons/calendar/models/EventType.py` — `calendar.event.type`. Optional hex `color`.
- `alycante/addons/calendar/models/Source.py` — `calendar.source`. `url` is required. `last_sync` and `last_error` are writable so a later sync can fill them.
- `alycante/addons/calendar/data/permissions.yaml` — `Administration` CRUD and `Internal` read on all three models.
- `alycante/addons/calendar/data/event_types.yaml` — Seeded types Réunion, Personnel, and Rappel.
- `alycante/addons/calendar/views/` — List and form pages, plus `EventCalendar.tsx` (`/calendar`).

## Architecture & Data Flow

### Models

| Model | Stored fields |
|-------|----------------|
| `calendar.event.type` | `name` (required), `color` (`#RGB` or `#RRGGBB`), `sequence` (default 10). `event_ids` is the inverse of `calendar.event.event_type_id`. |
| `calendar.source` | `name`, `url` (both required), `active` (default true), `last_sync`, `last_error`. `event_ids` is the inverse of `source_id`. Deleting a source cascades to its events. Sync writes `last_sync` and `last_error` ([`./ics-sync.md`](./ics-sync.md)). |
| `calendar.event` | `name`, `event_type_id` (`ondelete="set null"`), `date_start` (required datetime), `date_stop`, `all_day`, `description`, `location`. Recurrence: `freq` (`daily` / `weekly` / `monthly` / `yearly`), `interval` (default 1), `byday` (`MO,WE`), `until`, `count`, `rrule`, `exdates` (text, one date per line). Exception: `series_id` (`ondelete="cascade"`, self) and `recurrence_origin` (both or neither; the target must be a series, not another exception). External link: `source_id` and `external_uid` (unique together). `exception_ids` is the inverse of `series_id`. |

`user_id` and `group_id` are the usual owner columns added when the addon is loaded.

### Recurrence rule

`rrule` stores the RFC 5545 value without the `RRULE:` prefix. It is the string [`./occurrences.md`](./occurrences.md) expands for a visible window.

Structured parts are only `FREQ`, `INTERVAL`, `BYDAY`, `UNTIL`, and `COUNT`. `BYDAY` accepts plain weekday codes. `1MO` and `BYSETPOS` are not structured.

1. **Create.** `create()` copies `vals` and calls `_prepare_create_vals()` before `super().create()`:
   - A non-structured `rrule` is kept. `freq`, `interval`, `byday`, `until`, and `count` are set to `None` in that dict so the integer default for `interval` is not applied.
   - Structured fields rebuild `rrule`. `INTERVAL` is omitted when it is 1. `UNTIL` wins over `COUNT` only by rejection: both together raise `ValidationError`. An empty `freq` clears `rrule`.
   - A structured `rrule` written without those fields is parsed back into them, then canonicalized.
2. **Write.** `_check_write()` validates the stored row overlaid with `vals` and does not change `vals` (the `UPDATE` is already prepared). `_on_write()` runs after commit:
   - A non-structured rule already stored, or an explicit non-structured `rrule` in this request, is left as-is and the structured fields are cleared.
   - Structured fields in the request rebuild `rrule` from the row just written.
   - A structured `rrule` written on its own is parsed into the structured fields.
   - The follow-up `write()` uses `recordset.env.with_context(calendar_skip_rrule_sync=True)["calendar.event"]`. `Recordset` has no `with_context`, so the flag has to be on that environment or the hook recurses.

`date_stop` must be greater than or equal to `date_start`. Weekdays are stored as `MO,TU,WE,TH,FR,SA,SU` without duplicates.

### Pages and menu

| Page id | Type | Path | Notes |
|---------|------|------|-------|
| `calendar.event.calendar` | `calendar` | `/calendar` | Menu entry. Renders `ModelListPage` with `path` `/calendar/events` so create and row links hit the event form. Same collection route as the list (`/api/calendar/events/`). |
| `calendar.event.list` | `list` | `/calendar/events` | Declares the same `calendar` block (`date_start`, `date_stop`, `name`, `event_type_id`, `all_day`), which adds Calendar to the view selector. |
| `calendar.event.form` | `form` | `/calendar/events/:id` | Recurrence tab (structured fields, `rrule`, `exdates`) and External tab (`series_id`, `recurrence_origin`, `source_id`, `external_uid`, readonly `exception_ids`). |
| `calendar.event.type.list` / `.form` | `list` / `form` | `/calendar/event-types` | `api_prefix: 'calendar/event-types'` on both pages. The default plural of `event.type` would be `event.types`. |
| `calendar.source.list` / `.form` | `list` / `form` | `/calendar/sources` | Default prefix `calendar/sources`. |

Sidebar root `calendar.menu` (sequence 18): Calendar, Events, Event Types, Sources.

`Administration` has create, read, write, and unlink on all three models. `Internal` has read only. Rules are `noupdate: true`.

## Invariants & Gotchas

- **Import order.** `models/__init__.py` must import `EventType` and `Source` before `Event`. Table creation follows registry order and inlines foreign keys.
- **Custom rules survive a form save.** The form posts structured fields together with `rrule`. When `rrule` is not structured, the follow-up write clears those fields instead of rebuilding the rule.
- **`_check_write` cannot add `rrule`.** New column values have to be in the dict passed to `create()`, or written again from `_on_write`.
- **Shared collection route.** `EventList.tsx` is listed before `EventCalendar.tsx` in the manifest. The list page owns `GET/POST /api/calendar/events/`.
- **Calendar grid.** `?view=calendar` on the event list records the mode. The grid itself is still the list template.

## How to Extend or Modify

- **Add a field to an event form:** declare it on `calendar.event`, then add a field spec in `views/EventForm.tsx`. Upgrade with `./setup/run-cli.sh upgrade calendar`.
- **Keep a new RRULE part structured:** extend `STRUCTURED_PARTS` and `build_rrule()` / `parse_structured_rrule()` together, and cover it in `tests/test_calendar_models.py`. Expansion of the stored string is separate: [`./occurrences.md`](./occurrences.md).
- **Install:** `./setup/run-cli.sh sync && ./setup/run-cli.sh install calendar`.
