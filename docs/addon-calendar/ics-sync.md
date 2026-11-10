# ICS Import and Resync

## Purpose & Scope

This guide documents how a `calendar.source` URL becomes `calendar.event` rows. Sync is manual: `POST /api/calendar/sources/<id>/sync/`. There is no scheduler. Google Calendar is supported by pasting the secret iCal address into `url`. The download refuses hosts that resolve to a non-public address. Parsing and the address check do not need PostgreSQL.

Occurrence expansion of the stored rule is documented in [`./occurrences.md`](./occurrences.md). The event fields themselves are documented in [`./models.md`](./models.md).

## Key Files & Symbols

- `alycante/addons/calendar/models/ics.py` — `parse_ics()`, `IcsFeed`, `IcsEvent`. Uses `icalendar`. No network and no database.
- `alycante/addons/calendar/models/fetch.py` — `fetch_ics()`, `validate_fetch_target()`, `FetchTarget`. `TIMEOUT_SECONDS` (15), `MAX_BYTES` (5 MiB), `MAX_REDIRECTS` (5).
- `alycante/addons/calendar/models/sync.py` — `sync_source(env, source_id)`.
- `alycante/addons/calendar/controllers/sync.py` — `CalendarSourceSyncView` at `calendar/sources/<int:source_id>/sync/`.
- `alycante/addons/calendar/views/SourceList.tsx` — Sync action, shown when one source row is selected.
- `frontend/src/core/templates/actionUrl.ts` — `resolveActionApi()` replaces `<id>` in an action URL with that selected row.
- `tests/test_calendar_ics.py` — Simple event, all-day, series, `RECURRENCE-ID`, SSRF cases, upsert, and the HTTP contract.

## Architecture & Data Flow

```mermaid
flowchart LR
  url["calendar.source.url"] --> guard["Address check"]
  guard --> download["GET body"]
  download --> parse["parse_ics"]
  parse --> apply["Upsert by UID"]
  apply --> event["calendar.event"]
```

1. **Permission.** When ACL is enforced, the caller needs read and write on `calendar.source`, and create, write, and unlink on `calendar.event`. The writes then run with `env.sudo()` so a feed created by one administrator can be resynced by another. New imported rows set `user_id` and `group_id` to empty. An update does not change the owner. `Internal` has read only, so that group receives 403.
2. **Address check.** The scheme must be `http` or `https`. `localhost` and any name ending in `.localhost` are refused before DNS. A numeric host and an address `inet_aton` accepts (decimal, hex, octal, or a short form such as `127.1`) are checked as that address. Any other name is resolved, and every answer is checked. Loopback, private, link-local, multicast, unspecified, and reserved addresses are refused, including an IPv4 address carried in an IPv6-mapped address. One refused answer rejects the host. The TCP connection uses the first address from that check, with the original host kept for SNI and the `Host` header. A later public address is not tried.
3. **Download.** Redirects are followed up to five times, and each target is checked again. The body stops at 5 MiB. The socket times out after 15 seconds. `Accept-Encoding` is not sent, so the server returns plain text. A non-200 status, a timeout, or a TLS error becomes `ValidationError`. The message does not include the URL.
4. **Parse.** Each `VEVENT` needs a `UID` and a start. `SUMMARY` becomes `name` (the UID is used when the summary is empty). `DTSTART` / `DTEND` become `date_start` / `date_stop`. A date value sets `all_day`; the stop stays the exclusive iCalendar end, including the one-day end `icalendar` supplies when `DTEND` is absent. A `DURATION` is applied by `icalendar` before the stop is read. Aware times become naive UTC. A floating time is treated as UTC, which is the same rule as the rest of the addon.
5. **Recurrence.** The first `RRULE` is stored without the `RRULE:` prefix. `create` / `write` on `calendar.event` still split a structured rule into `freq`, `interval`, `byday`, `until`, and `count`. A richer rule such as `BYSETPOS` stays in `rrule`. `EXDATE` is one value per line: `YYYYMMDD` for a date, `YYYYMMDDTHHMMSSZ` for a UTC instant.
6. **Identity.** A master (no `RECURRENCE-ID`) uses the iCalendar UID as `external_uid`. An exception uses `uid#YYYYMMDDTHHMMSSZ` and sets `series_id` to the master row plus `recurrence_origin`. Masters are written first. The same UID later in the file replaces an earlier one. `STATUS:CANCELLED` is not imported. An exception whose master is missing, and was not cancelled, fails the sync before any event write.
7. **Delete.** After the upsert, rows of this source whose `external_uid` is not in the file are deleted, including a row linked to the source with an empty UID. A row with an empty `source_id`, and a row linked to another source, is not selected.
8. **Bookkeeping.** Success sets `last_sync` to naive UTC and clears `last_error`. Failure sets `last_error` to the validation message and leaves `last_sync` as it was. A missing source is 404 and does not write `last_error`.

The list action posts to `/api/calendar/sources/<id>/sync/` after a confirmation. The response is `{ "created", "updated", "deleted" }`.

## Invariants & Gotchas

- **The feed is the source of truth for imported rows.** The next sync rewrites the ICS fields of every event that belongs to that source. `event_type_id` is not in the feed, so a type chosen on the form survives.
- **Manual events stay.** Only `source_id` equal to this source is read. Creating an event by hand leaves `source_id` empty.
- **Imported rows are unowned.** `user_id` is set only on create, and only to empty, so model-level write is enough for the next administrator. An owner already stored on an update is left as it is.
- **One bad event fails the file.** A missing UID, a start after the end, or an exception without a series raises `ValidationError`. Events already written earlier in that same call stay written, because each ORM `create` / `write` commits on its own. Parsing finishes before the first event write, so a broken document does not delete the previous feed.
- **The URL is not copied into `last_error`.** A secret iCal link stays on `calendar.source.url`.
- **Shared address space is not in the deny list.** `100.64.0.0/10` is not private, loopback, or link-local, so it is allowed. A name that has one public answer and one private answer is refused.
- **There is no OAuth and no Google API.** The value in `url` is fetched as a normal ICS document.

## How to Extend or Modify

- **Change which addresses are refused:** edit `_is_blocked()` / `_blocked_hostname()` in `models/fetch.py` and extend the URL cases in `tests/test_calendar_ics.py`. Keep the connection on the checked address.
- **Map another iCalendar property:** extend `IcsEvent` and `_vals()` together. A new stored column still has to exist on `calendar.event` ([`./models.md`](./models.md)).
- **Call sync from somewhere else:** `sync_source(env, source_id)`. The HTTP view is only the session wrapper.
