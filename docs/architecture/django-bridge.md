# Django bridge

Django provides the HTTP server and REST framework — not business persistence. The `api/` package connects Django URLs to the Alycante ORM.

## Design principle

| Layer | Uses |
|-------|------|
| Django | URL routing, middleware, DRF serializers/renderers, CORS |
| Alycante ORM | All business models, queries, schema |
| Django ORM | Not used for addon data |

Run `python manage.py migrate` once for Django-internal tables only. That command does **not** bootstrap the Alycante ORM (so it cannot block on business-schema `ALTER TABLE`). Business tables are created by `alycante.bootstrap()` → `sync_registry()` on the first API request after `runserver` binds port 8000.

## Key files

| File | Role |
|------|------|
| `manage.py` | Django CLI entry |
| `config/settings.py` | Django + Alycante env vars |
| `config/urls.py` | Mounts `api.urls` under `/api/` |
| `api/alycante.py` | Bootstraps ORM, registers env provider |
| `api/urls.py` | Builds `urlpatterns` from `route_registry` |

## Bootstrap on first request

`api/alycante.py` caches a process-wide environment. `AppConfig.ready()` and URL import do **not** call `get_env()`, so `runserver` can bind port 8000 immediately.

The first HTTP request (via `AlycanteTransactionMiddleware`) calls `get_env()` → `bootstrap()`, which:

1. Connects to PostgreSQL
2. Loads `core` + installed addons
3. Syncs schema (if `ALYCANTE_INIT_DB`)
4. Binds pages, menus, and routes, then `refresh_urlpatterns()`

The environment is cached for the process lifetime. Live SQL connections are **thread-local**: each Django request thread gets (or reconnects) its own socket via `db_connect()`, so a timed-out connection cannot poison later requests. Before schema sync, bootstrap terminates leftover sessions of the same DB user that are idle-in-transaction or waiting on a lock. Failed bootstrap and every HTTP request end with a rollback so a crashed request cannot leave PostgreSQL `idle in transaction`. Sessions also set `lock_timeout` (15s), `statement_timeout` (300s), and `idle_in_transaction_session_timeout` (60s).

## Dynamic URL building

`api/urls.py`:

```python
def _build_urlpatterns():
    import api.alycante  # register env provider
    return route_registry.as_django_urls()

urlpatterns = _build_urlpatterns()
```

Each `RouteDefinition` in `route_registry` becomes a Django `path()` with the appropriate DRF view.

`refresh_urlpatterns()` rebuilds the list and clears Django's URL cache — called after module install/upgrade/uninstall.

## URL path conversion

Registry routes use form `/api/demo/contacts/`. Django paths strip the `/api/` prefix and convert `<id>` to `<int:record_id>`:

```
/api/demo/contacts/<id>/  →  demo/contacts/<int:record_id>/
```

See `_django_path()` in `alycante/http/binding.py`.

## Middleware

`alycante.http.middleware.AlycanteTransactionMiddleware`:

- Rolls back any open ORM transaction before handling a request
- Always rolls back in `finally` (including when `get_env()` / bootstrap fails)
- Ensures clean cursor state for each API call

Registered in `config/settings.py` `MIDDLEWARE`.

## CORS

Configured for Vite dev server:

```
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Allows the frontend on port 5173 to call `/api` on port 8000.

## Settings bridge

`config/settings.py` exposes Alycante variables to Django:

```python
ALYCANTE_ADDONS_PATH = os.getenv("ALYCANTE_ADDONS_PATH", "alycante/addons")
CUSTOM_ADDONS_PATH = os.getenv("CUSTOM_ADDONS_PATH", "")
ALYCANTE_ADDONS = _env_list("ALYCANTE_ADDONS", "")
ALYCANTE_INIT_DB = _env_bool("ALYCANTE_INIT_DB", True)
```

Same `.env` file is loaded by `sql_db.py` and `modules/registry.py`.

## Request path example

```
GET http://127.0.0.1:8000/api/demo/contacts/
  → config.urls (prefix api/)
  → api.urls urlpatterns
  → BoundListView_demo_contact_list (auto CRUD)
  → get_env()["demo.contact"].search(...).read(...)
  → JSON Response
```

## Testing reset

```python
from api.alycante import reset_env
reset_env()  # clear cached Environment (tests)
```

## Related

- [HTTP and API](http-and-api.md)
- [Configuration](../configuration.md)
- [Architecture overview](overview.md)
- [Module lifecycle](module-lifecycle.md)
