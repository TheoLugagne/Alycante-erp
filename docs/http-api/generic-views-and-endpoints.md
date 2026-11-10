# Custom HTTP Controllers

## Purpose & Scope

Custom controllers allow addons to expose non-CRUD REST endpoints under `/api/` using Django REST Framework views. While standard model `list`, `kanban`, `calendar`, and `form` pages automatically receive CRUD endpoints from their TSX `pageDefinition`, custom controllers handle platform services (health, bootstrap, authentication, module management, metadata introspection) and specialized business operations (multi-model workflows, aggregations, webhooks).

## Key Files & Symbols

- `alycante/http/routing.py` — `@route(path, *, name=None, module=None, methods=("GET",))`, `_guess_addon_module()`: Decorator that registers a DRF view class in `route_registry`.
- `alycante/http/env.py` — `get_env()`: Returns the active request's ORM `Environment` (scoped to the logged-in user uid when a session is active).
- `alycante/http/views.py` — `PublicAPIView`, `AuthenticatedAPIView`, `SuperuserAPIView`, `orm_error_response()`: Base DRF view classes and ORM exception-to-HTTP converter.
- `alycante/modules/registry.py` — `_import_controller_modules()`, `load_addon()`, `reload_addon()`: Discovers and imports `controllers/*.py` files when Django is configured.
- `alycante/addons/core/controllers/health.py` — `CoreHealthView` (`health/`), `CoreBootstrapView` (`bootstrap/`), `CoreMenuListView` (`menus/`), `CorePageListView` (`pages/`), `CorePageColumnsView` (`pages/<str:page_id>/columns/`), `CoreStyleListView` (`styles/`).
- `alycante/addons/core/controllers/auth.py` — `AuthRegisterView`, `AuthLoginView`, `AuthLogoutView`, `AuthMeView`.
- `alycante/addons/core/controllers/metadata.py` — `CoreModelFieldsView`, `CoreModelNameGetView`, `CoreModelOnchangeView`, `CoreModelReadView`.
- `alycante/addons/core/controllers/modules.py` — `CoreModuleListView`, `CoreModuleInstallView`, `CoreModuleUninstallView`, `CoreModuleUpgradeView`.

## Architecture & Data Flow

### 1. Controller Discovery and Loading

During `load_addon(addon_name)` in `alycante/modules/registry.py`:

1. After importing the addon's `models/`, `load_addon()` checks `load_http` (which defaults to `_django_configured()`, i.e. `django.conf.settings.configured`).
2. When `load_http` is true, `_import_controller_modules(addon_name)` calls `_iter_addon_module_files(addon_name, "controllers", all_modules=True)`.
3. Unlike `models/` (which only imports `models/__init__.py` when present), `controllers/` imports **every** `*.py` file in sorted order whose stem does not start with `_` (under the synthetic module namespace `alycante.loaded_addons.<addon>.controllers.<stem>`).
4. Executing `@route(...)` on each view class registers a `RouteDefinition` in `route_registry`.
5. When an addon is upgraded (`reload_addon()`), `route_registry.unregister_module(addon_name)` removes all routes belonging to that addon, `_purge_addon_modules(addon_name)` evicts `alycante.loaded_addons.<addon>.*` from `sys.modules`, and the controller files are re-imported.

### 2. The `@route` Decorator

Defined in `alycante/http/routing.py`:

```python
@route(
    path: str,
    *,
    name: str | None = None,
    module: str | None = None,
    methods: tuple[str, ...] = ("GET",),
)
```

- `path`: URL pattern relative to `/api/` (e.g. `"myapp/summary/"` or `"models/<path:model_name>/fields/"`). `RouteRegistry.register()` strips leading `/` and appends a trailing `/` if missing.
- `name`: Unique route identifier in `route_registry` and Django's URL resolver (defaults to `view_cls.__name__`).
- `module`: Addon slug owning the route. If omitted, `_guess_addon_module(view_cls)` inspects `view_cls.__module__` for `alycante.loaded_addons.<slug>.*` or `alycante.addons.<slug>.*`. Explicitly passing `module="<slug>"` is recommended so `unregister_module("<slug>")` reliably cleans up the route on uninstall/reload.
- `methods`: Informational tuple of HTTP verbs (default `("GET",)`). Note that DRF dispatches by method handlers defined on the `APIView` subclass (`def get`, `def post`, `def patch`, `def delete`, `def put`).

### 3. Accessing the ORM via `get_env()`

Inside a controller method (`get`, `post`, `patch`, etc.):

- Call `env = get_env()` (from `alycante/http/env.py`) to obtain the current request's `Environment`.
- When the user is logged in, `get_env()` returns an `Environment` scoped via `env.with_user(uid)`, so all `search()`, `read()`, `create()`, `write()`, and `unlink()` calls enforce model ACL (`core.model.access`) and record ownership rules.
- For system operations that must bypass user ACL (e.g. looking up `core.users` during login/registration or reading global bootstrap parameters), call `env = get_env().sudo()`.
- Wrap ORM operations in `try ... except (ValidationError, MissingError, AccessError, AlycanteError) as exc: return orm_error_response(exc)` to return standardized HTTP error statuses (`400`, `404`, `403`).

### 4. When to Use Custom Controllers vs Auto CRUD

| Scenario | Recommended Mechanism |
|----------|-----------------------|
| Standard model list, search, detail, create, update, or bulk delete | TSX `pageDefinition` auto-CRUD (`alycante/http/binding.py`) |
| Custom page (`type: 'custom'`) needing a bespoke JSON payload | Custom controller in `controllers/*.py` + `api_route` on `pageDefinition` |
| Multi-model transactions, RPC-style actions, or aggregations | Custom controller in `controllers/*.py` |
| Public webhooks, health checks, or auth/session endpoints | Custom controller subclassing `PublicAPIView` |

## Invariants & Gotchas

- **Every non-underscore `.py` file in `controllers/` is imported**: Because `_iter_addon_module_files(..., "controllers", all_modules=True)` is used, do not import sibling controller files from `controllers/__init__.py`—doing so would execute `@route` twice under two module names and raise `AlycanteError: Route name '...' is already registered`. Prefix helper-only modules with an underscore (e.g. `controllers/_helpers.py`).
- **Always inherit from `PublicAPIView`, `AuthenticatedAPIView`, or `SuperuserAPIView`**: Plain DRF `APIView` uses default DRF authentication/CSRF settings rather than Alycante's `alycante_uid` session check. Always subclass one of the base views in `alycante/http/views.py`.
- **Specify `module="<slug>"` on `@route`**: If a reusable view class is imported from another module and decorated, `_guess_addon_module()` may resolve the wrong module name unless `module` is passed explicitly.

## How to Extend or Modify

- **Adding a custom controller to an addon**:
  1. Create `alycante/addons/<slug>/controllers/<feature>.py` (do not create or re-export in `__init__.py`).
  2. Subclass `AuthenticatedAPIView` (or `PublicAPIView` / `SuperuserAPIView`) from `alycante.http.views`.
  3. Decorate the class with `@route("<slug>/<endpoint>/", name="<slug>.<endpoint>", module="<slug>", methods=("GET", "POST"))`.
  4. Use `env = get_env()` to query models and `orm_error_response(exc)` to handle `AlycanteError` exceptions.
  5. Upgrade or reinstall the module (`python cli/modules -u <slug>` or `POST /api/modules/<slug>/upgrade/`) so `_import_controller_modules()` loads the new route and `refresh_urlpatterns()` exposes it to Django.
- **See also**: [`./routing-and-registries.md`](./routing-and-registries.md), [`./generic-views-and-endpoints.md`](./generic-views-and-endpoints.md), and [`./authentication.md`](./authentication.md).
