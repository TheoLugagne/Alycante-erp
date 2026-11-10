# Calendar Addon — Documentation Index

## Overview

The `calendar` addon (`alycante/addons/calendar/`, `depends: ["core"]`) stores events, colored event types, and external calendar sources. List and form pages are generic `ModelListPage` / `ModelFormPage` views. The menu entry `/calendar` is a `type: 'calendar'` page rendered by `ModelCalendarPage` (month, week, and day). Series are stored on the event and expanded for the visible window. A source stores an HTTP or HTTPS ICS URL. Sync downloads that feed, upserts its events, and refuses addresses that are not public.

Primary codebase location:
- `alycante/addons/calendar/` — Manifest, ORM models (`models/Event.py`, `models/EventType.py`, `models/Source.py`, `models/rrule.py`, `models/occurrences.py`, `models/ics.py`, `models/fetch.py`, `models/sync.py`), controllers (`controllers/occurrences.py`, `controllers/sync.py`), React pages (`views/`), `views/menus.yaml`, seed types (`data/event_types.yaml`), and `data/permissions.yaml`.
- `tests/test_calendar_models.py` — RRULE helpers, create/sync rules, page and menu registration, and relational checks. No PostgreSQL.
- `tests/test_calendar_occurrences.py` — Window expansion (no database) and the occurrences HTTP contract.
- `tests/test_calendar_ics.py` — ICS parsing, the SSRF guard, source upsert/delete, and `POST /api/calendar/sources/<id>/sync/`. No PostgreSQL.
- `tests/test_calendar_page.py` — `pageDefinition` parsing for `type: 'calendar'`, rejection of a non-date start or stop, and collection-route binding.
- `frontend/tests/core/calendarView.test.ts` — Month and week window bounds, and grouping of occurrences onto grid days.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./models.md`](./models.md) | `calendar.event`, `calendar.event.type`, `calendar.source`, structured `rrule` rebuild, permissions, menus, and list/form pages | Adding calendar fields, changing recurrence validation, or editing the event, type, or source pages |
| [`./occurrences.md`](./occurrences.md) | Window expansion with `dateutil`, `exdates`, exceptions, and `GET /api/calendar/events/occurrences/` | Changing how a series fills a visible window, or calling that endpoint |
| [`./ics-sync.md`](./ics-sync.md) | ICS download, SSRF guard, UID upsert, and `POST /api/calendar/sources/<id>/sync/` | Changing how an external feed is fetched or written onto `calendar.event` |
