# Controllers (custom HTTP)

The `controllers/` folder holds Python modules with custom REST endpoints. Use it **only** for non-CRUD behavior — standard list/detail API is auto-generated from `pageDefinition`.

## When to use controllers

| Use controllers | Use pageDefinition auto CRUD |
|-----------------|------------------------------|
| Health checks, webhooks | Model list/detail/form pages |
| Aggregated stats | Searchable tables |
| Multi-model operations | Single-model CRUD |
| Platform endpoints (menus, pages) | Business entity CRUD |

The `demo` addon has **no** `controllers/` folder — its contact CRUD comes entirely from TSX page definitions.

## Loading

When Django is configured, `load_addon()` imports every `controllers/*.py` file (except `_*.py`). Each `@route`-decorated class is registered in `route_registry`.

Controllers are **not** reloaded on every request — module install/upgrade triggers `reload_addon()` and URL refresh.

## The `@route` decorator

Defined in `alycante/http/routing.py`:

```python
@route(path, name=..., module=...)
```

| Parameter | Description |
|-----------|-------------|
| `path` | URL segment under `/api/`, e.g. `"health/"` → `/api/health/` |
| `name` | Unique route name, e.g. `"core.health"` |
| `module` | Addon slug for namespacing |

## Example: core platform endpoints

From `alycante/addons/core/controllers/health.py`:

```python
from alycante.http.routing import route
from alycante.http.views import HealthView, MenuListView, PageListView, StyleListView


@route("health/", name="core.health", module="core")
class CoreHealthView(HealthView):
    pass


@route("menus/", name="core.menu.list", module="core")
class CoreMenuListView(MenuListView):
    pass


@route("pages/", name="core.page.list", module="core")
class CorePageListView(PageListView):
    pass


@route("styles/", name="core.style.list", module="core")
class CoreStyleListView(StyleListView):
    pass
```

These thin subclasses expose built-in DRF views that read from ORM registries.

## Example: custom business endpoint

```python
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import PublicAPIView
from rest_framework.response import Response


@route("myapp/summary/", name="myapp.summary", module="myapp")
class MyAppSummaryView(PublicAPIView):
    def get(self, request):
        env = get_env()
        count = len(env["myapp.contact"].search([]))
        return Response({"contact_count": count})
```

Access the ORM via `get_env()` — the same environment bootstrapped on the first API request.

## Base view classes

In `alycante/http/views.py`:

| Class | Purpose |
|-------|---------|
| `PublicAPIView` | Unauthenticated DRF APIView (login, register, bootstrap, health, styles, pages) |
| `AuthenticatedAPIView` | Requires an active session user |
| `SuperuserAPIView` | Requires an authenticated superuser |
| `HealthView` | Registry health check |
| `MenuListView` | Menu tree JSON |
| `PageListView` | Page registry JSON |
| `StyleListView` | Addon stylesheet registry JSON |
| `ModelListCreateView` | Generic list/create (used by auto CRUD) |
| `ModelDetailView` | Generic read/update/delete (used by auto CRUD) |

Module management endpoints live in `alycante/addons/core/controllers/modules.py`.

## Request flow

```mermaid
sequenceDiagram
  participant Client
  participant Django
  participant Middleware
  participant View
  participant ORM

  Client->>Django: GET /api/myapp/summary/
  Django->>Middleware: AlycanteTransactionMiddleware
  Middleware->>View: MyAppSummaryView.get
  View->>ORM: get_env() search/read
  ORM-->>View: data
  View-->>Client: JSON Response
```

`AlycanteTransactionMiddleware` rolls back the ORM transaction before each request and again in `finally`, so a failed request cannot leave PostgreSQL idle-in-transaction.

## Related

- [HTTP and API architecture](../architecture/http-and-api.md)
- [Views and pages](views-and-pages.md)
- [Django bridge](../architecture/django-bridge.md)
