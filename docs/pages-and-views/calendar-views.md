# Calendar Views

## Purpose & Scope

A calendar page (`type: 'calendar'`) or a `calendar` block on a `type: 'list'` page declares which model fields mark the start, stop, title, color, and all-day flag of a record. This guide covers the `pageDefinition` schema, backend validation, collection routing, TypeScript types, and the list-page view selector.

## Key Files & Symbols

- `alycante/http/tsx_pages.py` — `parse_calendar_config(raw, *, page_type, context)`: Validates the `calendar` dict extracted from `pageDefinition`.
- `alycante/http/pages.py` — `COLLECTION_PAGE_TYPES`, `_validate_calendar_fields(env, page)`, `_build_page_definition()`: Checks date and color fields against the ORM model and appends calendar field names to `page.fields`.
- `alycante/http/binding.py` — `_register_model_page_route()`, `_has_list_page_for_route()`: Binds `GET/POST /api/<prefix>/` for `calendar` pages unless a `list` page already registered that route.
- `frontend/src/core/types.ts` — `CalendarConfig`, `PageType`, `CollectionViewMode`.
- `frontend/src/core/pageMeta.ts` — `enrichPageDefinition()`: Resolves a `calendar` page to the same collection URL as `list`.
- `frontend/src/core/viewMode.ts` — `collectionViewModeFromSearch()`: Reads `?view=calendar` on a list page.
- `frontend/src/core/ModelListPage.tsx` — Adds a Calendar entry to the view selector when `page.calendar` is set, and renders `ModelCalendarPage` for that mode.
- `frontend/src/core/ModelCalendarPage.tsx` — Loads the visible window and patches a moved simple event.
- `frontend/src/core/templates/CalendarViewTemplate.tsx` — Month, week, and day grid.
- `frontend/src/core/calendarUtils.ts` — Window bounds, overlap domain, span grouping, and drag payload. Pure functions, covered by `frontend/tests/core/calendarView.test.ts`.
- `tests/test_calendar_page.py` — Parses a `calendar` page, refuses a start or stop field that is not `Date` or `Datetime`, and checks collection-route binding. No PostgreSQL.
- `alycante/http/binding.py` — `_search_filters_for_page()`: Adds `dateStart` and `dateStop` to the bound list view's search filters so the overlap domain is accepted.

## Architecture & Data Flow

### 1. Declaring a Calendar Page & Backend Validation

```tsx
export const pageDefinition = {
  id: 'calendar.event.calendar',
  name: 'Calendar',
  type: 'calendar',
  model: 'calendar.event',
  path: '/calendar',
  calendar: {
    dateStart: 'date_start',
    dateStop: 'date_stop',
    titleField: 'name',
    colorField: 'event_type_id',
    allDayField: 'all_day',
  },
} as const
```

The same `calendar` object can sit on a `type: 'list'` page. In that case the list stays the default view and Calendar appears in the view selector.

1. **Static schema (`parse_calendar_config`)**:
   - `type: 'calendar'` requires a `calendar` object.
   - A `calendar` object is allowed only when `type` is `'list'` or `'calendar'`.
   - `dateStart`: required non-empty string.
   - `titleField`: optional non-empty string, default `"name"`.
   - `dateStop`, `colorField`, and `allDayField`: optional non-empty strings.
2. **Field list**: `_build_page_definition()` appends `dateStart`, `titleField`, and any set optional names to `page.fields` and `page.field_specs` when they are not already declared.
3. **ORM field check (`_validate_calendar_fields`)**, when an environment is present during view load:
   - `dateStart` must exist and be `Date` or `Datetime`.
   - `dateStop`, when set, has the same constraint.
   - `colorField`, when set, must be `Many2One`, `Selection`, or `Char`.
   - A missing or wrong-typed field raises `AlycanteError`.

### 2. Route Binding

- `api_route_for_page("calendar", api_prefix)` resolves to `/api/{api_prefix}/`, the same collection URL as `list` and `kanban`.
- `_register_model_page_route()` skips a `calendar` page when a `list` page already owns that `api_route`, so the calendar page reuses the list page's `ModelListCreateView`.
- A `calendar` page with no sibling `list` page binds its own collection route (`GET` and `POST`).
- `core.page.page_type` accepts `calendar` alongside `list`, `form`, and `kanban`.

### 3. List View Selector

On a list page that declares `calendar`, `ModelListPage` shows Calendar next to List and, when present, Kanban. Choosing Calendar sets `?view=calendar`. Choosing List removes the `view` parameter. `collectionViewModeFromSearch()` ignores `view=calendar` when the page has no `calendar` config.

`PagePathsProvider` treats a `calendar` page as a collection page for `useListPageForModel()`, the same way it treats `kanban`.

### 4. Grid (`ModelCalendarPage`)

`type: 'calendar'` renders `ModelCalendarPage`. A `type: 'list'` page with a `calendar` block does the same when `?view=calendar`.

The toolbar walks the visible window (`date` is `YYYY-MM-DD`; omitted means today) and switches `mode` among `month` (default, parameter omitted), `week`, and `day`. Weeks start on Monday. The month grid is six weeks. Dates are stored in UTC and drawn in the browser timezone. An `all_day` span uses the UTC civil dates and keeps an exclusive end, so Monday `00:00Z` through Tuesday `00:00Z` is Monday only.

Loading:

- `calendar.event` calls `GET /api/calendar/events/occurrences/?start=&end=`. A search domain on the page is applied in the browser after that response. See [`../addon-calendar/occurrences.md`](../addon-calendar/occurrences.md).
- Any other model calls its collection route with an overlap domain: `dateStart <= window end` and (`dateStop >= window start` or `dateStop` empty). With no `dateStop`, the domain keeps starts inside the window. The bound list view accepts those date fields even when `page.search` does not list them.

A click on an empty slot opens the create form with `initialValues` on `dateStart`. A click on an event opens that record. A calculated occurrence uses the master id, so it opens the series. Dragging a simple event sends `PATCH` with `dateStart` and, when the record has an end, `dateStop`, preserving the duration. A row with `computed: true` or a non-empty `rrule` is drawn dashed, labeled as a series, and is not draggable.

`colorField` on a many2one loads the related records and reads each record's `color` hex, the same way kanban loads its columns. A selection or plain string falls back to a fixed palette.

## Invariants & Gotchas

- **Shared collection route**: When a `list` page and a `calendar` page share `/api/<prefix>/`, the bound view's `fields` come from the `list` page. Put every field the calendar needs on that list page as well, or declare them in the list page's `calendar` block so they are appended there.
- **`dateStart` is required even on a list page**: Omitting it raises at parse time. A `Char` or `Integer` start field is rejected later, when the model registry is available.
- **Shared collection route and the window domain**: The overlap domain is sent to whichever list view owns `/api/<prefix>/`. That view accepts `dateStart` and `dateStop` only when its page declares `calendar`. Put the `calendar` block on the list page as well when a list and a calendar page share the route.
- **Series slots are not rows**: Opening or dragging uses the record id. A calculated slot's id is the master, and the grid refuses the drag. Edit the series in the form.

## How to Extend or Modify

1. Add `calendar: { dateStart, dateStop?, titleField?, colorField?, allDayField? }` to a `list` or `calendar` `pageDefinition`.
2. Point `dateStart` (and `dateStop`, when used) at a `Date` or `Datetime` field.
3. Point `colorField`, when used, at a `Many2One`, `Selection`, or `Char` field.
4. Register the TSX file in the addon manifest `pages` list.

See also [`./page-definition.md`](./page-definition.md), [`./kanban-views.md`](./kanban-views.md), and [`../http-api/routing-and-registries.md`](../http-api/routing-and-registries.md).
