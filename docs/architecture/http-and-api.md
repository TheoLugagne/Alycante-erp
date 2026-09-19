# HTTP and API

The HTTP layer exposes Alycante data and registries through Django REST Framework. Routes come from two sources: **explicit controllers** (`@route`) and **auto-generated CRUD** from page definitions.

## Three registries

| Registry | File | Contents |
|----------|------|----------|
| `route_registry` | `alycante/http/registry.py` | URL → DRF view class |
| `page_registry` | `alycante/http/pages.py` | Page metadata from TSX |
| `menu_registry` | `alycante/http/menu.py` | Sidebar tree |

All are in-memory singletons rebuilt on module install/upgrade/uninstall.

## Route sources

### 1. Custom controllers

Python files in `addons/*/controllers/` decorated with `@route`:

```python
@route("health/", name="core.health", module="core")
class CoreHealthView(HealthView):
    pass
```

Registered at addon load when Django is configured.

### 2. Auto CRUD from pages

`bind_pages_and_menus()` in `alycante/http/binding.py`:

1. `load_view_registries()` — parse manifest `pages` + `menus`, merge DB page overrides
2. `load_style_registries()` — parse manifest `styles[]` for installed addons
3. For each `list`/`detail`/`form` page with a `model`:
   - Create dynamic subclass of `ModelListCreateView` or `ModelDetailView`
   - Register in `route_registry` with methods GET/POST or GET/PATCH/DELETE
   - For each `list` page, also register `ModelUnlinkView` at `/api/{prefix}/unlink/` (POST)

Example: `demo.contact` list page → `GET/POST /api/demo/contacts/` and `POST /api/demo/contacts/unlink/`

## Generic DRF views

`alycante/http/views.py`:

| View | HTTP | ORM |
|------|------|-----|
| `ModelListCreateView` | GET list, POST create | `search()` + `create()` |
| `ModelDetailView` | GET, PATCH, DELETE | `read()` + `write()` + `unlink()` |
| `ModelUnlinkView` | POST bulk unlink | `browse()` + `unlink()` on `{ "ids": [...] }` |
| `HealthView` | GET | Registry status |
| `MenuListView` | GET | Menu tree |
| `PageListView` | GET | Page registry |
| `StyleListView` | GET | Addon stylesheet registry |
| `ModuleListView` | GET | Module catalog |
| `ModuleInstallView` | POST | `install_module()` |
| … | | |

Bound views set `model_name`, `fields`, and `search_filters` from `pageDefinition`.

## Request lifecycle

```mermaid
sequenceDiagram
  participant Client
  participant Django
  participant MW as TransactionMiddleware
  participant View
  participant Env as get_env()
  participant ORM

  Client->>Django: HTTP request
  Django->>MW: rollback stale tx
  MW->>View: dispatch
  View->>Env: get_env()
  Env->>ORM: search/read/write
  ORM-->>View: Recordset / dicts
  View-->>Client: JSON Response
```

`AlycanteTransactionMiddleware` ensures a clean transaction state per request. The rollback in `finally` always runs, even when bootstrap or the view raises.

Errors from `AlycanteError` are converted to JSON error responses via `orm_error_response()`. `AccessError` maps to **403**; unauthenticated data endpoints return **401**.

Logged-in requests use `env.with_user(uid)` so model ACL applies. System paths (`bootstrap`, seed load, metadata sync, session user lookup) use `env.sudo()`.

Data CRUD, menus, module install, and model metadata endpoints require a session. `GET /api/pages/` stays public and returns only login/register when unauthenticated; authenticated responses include a model page only when the user has `perm_read`, with `create` / `write` / `delete` stamped from model ACL.

## Page and menu loading

```
__manifest__.py
  pages[] → tsx_pages.load_page_definitions_from_manifest()
  menus   → pages.load_menus_from_manifest()
  styles[]→ styles.load_style_registries()
         → page_registry + view_menu_registry + style_registry
         → _bind_crud_routes() + _bind_menus()
```

Menu entries with `page:` resolve `frontend_path` and `api_route` from linked pages.

## API prefix rules

Model `demo.contact`:

- Prefix: `demo/contacts` (module + pluralized model name)
- List: `/api/demo/contacts/`
- Unlink: `/api/demo/contacts/unlink/` (POST body `{ "ids": [1, 2] }` → 204)
- Detail: `/api/demo/contacts/<id>/`

Pluralization: `alycante/http/pages.py` → `api_prefix_from_model()`.

## Rebinding at runtime

When modules change (`install_module`, `uninstall_module`, `upgrade_module`):

```python
rebind_pages_and_menus(installed_addon_names)
refresh_urlpatterns()  # api/urls.py
```

Static `@route` controllers persist; auto CRUD routes and menus are cleared and rebuilt.

## Key endpoints

| Endpoint | Source |
|----------|--------|
| `GET /api/health/` | `core` controller |
| `GET /api/menus/` | `core` controller |
| `GET /api/pages/` | `core` controller |
| `GET /api/styles/` | `core` controller |
| `GET /api/modules/` | `core` controller |
| `POST /api/modules/<slug>/install/` | `core` controller |
| `GET/POST /api/demo/contacts/` | Auto CRUD from demo list page |
| `POST /api/demo/contacts/unlink/` | Bulk unlink from demo list page |
| `GET/PATCH/DELETE /api/demo/contacts/<id>/` | Auto CRUD from demo detail page |

## Related

- [Controllers guide](../guides/controllers.md)
- [Views and pages](../guides/views-and-pages.md)
- [Django bridge](django-bridge.md)
- [Frontend](frontend.md)
