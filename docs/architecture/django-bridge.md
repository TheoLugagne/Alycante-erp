# Django bridge

Django provides the HTTP server and REST framework — not business persistence. The `api/` package connects Django URLs to the Alycante ORM.

## Design principle

| Layer | Uses |
|-------|------|
| Django | URL routing, middleware, DRF serializers/renderers, CORS |
| Alycante ORM | All business models, queries, schema |
| Django ORM | Not used for addon data |

Run `python manage.py migrate` once for Django-internal tables only. Business tables are created by `alycante.bootstrap()` → `sync_registry()`.

## Key files

| File | Role |
|------|------|
| `manage.py` | Django CLI entry |
| `config/settings.py` | Django + Alycante env vars |
| `config/urls.py` | Mounts `api.urls` under `/api/` |
| `api/alycante.py` | Bootstraps ORM, registers env provider |
| `api/urls.py` | Builds `urlpatterns` from `route_registry` |

## Bootstrap on startup

`api/alycante.py`:

```python
def get_env() -> Environment:
    global _env
    if _env is None:
        _env = bootstrap(init_db=settings.ALYCANTE_INIT_DB)
    return _env

set_env_provider(get_env)
```

First import of `api.urls` triggers `get_env()`, which:

1. Connects to PostgreSQL
2. Loads `core` + installed addons
3. Syncs schema (if `ALYCANTE_INIT_DB`)
4. Binds pages, menus, and routes

The environment is cached for the process lifetime.

## Dynamic URL building

`api/urls.py`:

```python
def _build_urlpatterns():
    import api.alycante  # ensure bootstrap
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
