# Routing, Registries & Request Lifecycle

## Purpose & Scope

This guide covers the in-memory HTTP and view registries (`route_registry`, `page_registry`, `page_extension_registry`, `view_menu_registry`, `menu_registry`, `style_registry`), how manifest declarations are bound into Django URL patterns (`bind_pages_and_menus`, `rebind_pages_and_menus`), how model names map to REST prefixes (`api_prefix_from_model`, `_django_path`), and how HTTP requests are wrapped in per-request database transactions and error handlers (`AlycanteTransactionMiddleware`, `AlycanteLocaleMiddleware`, `orm_error_response`).

## Key Files & Symbols

- `alycante/http/registry.py` — `RouteDefinition`, `RouteRegistry`, `route_registry`: Stores URL-to-DRF-view mappings and converts them to Django `path()` objects via `as_django_urls()`.
- `alycante/http/pages.py` — `PageRegistry` (`page_registry`), `PageExtensionRegistry` (`page_extension_registry`), `ViewMenuRegistry` (`view_menu_registry`), `api_prefix_from_model()`, `api_route_for_page()`, `load_view_registries()`, `load_addon_into_view_registries()`, `unregister_addon_from_view_registries()`.
- `alycante/http/menu.py` — `MenuDefinition`, `MenuRegistry` (`menu_registry`), `register_menu()`: Stores resolved sidebar menu items and builds the nested tree (`as_tree()`).
- `alycante/http/styles.py` — `StyleDefinition`, `StyleRegistry` (`style_registry`), `load_style_registries()`: Tracks addon CSS files declared in manifest `styles[]`.
- `alycante/http/binding.py` — `bind_pages_and_menus()`, `rebind_pages_and_menus()`, `refresh_addon_pages_and_menus()`, `unregister_addon_views()`, `_django_path()`, `_bind_crud_routes()`, `_bind_menus()`, `_is_bound_model_route()`.
- `alycante/http/middleware.py` — `AlycanteLocaleMiddleware`, `AlycanteTransactionMiddleware`: Manages active translation locale, thread-local current request, and per-request PostgreSQL transaction rollback.
- `alycante/http/request_context.py` — `set_current_request()`, `get_current_request()`: Thread-local storage for the active Django `HttpRequest`.
- `alycante/http/env.py` — `set_env_provider()`, `get_env()`, `reset_env_provider()`: Indirection hook connecting HTTP views to `api.alycante.get_env`.
- `alycante/http/views.py` — `orm_error_response()`: Maps `AlycanteError` subclasses to HTTP status codes.
- `api/alycante.py` — `get_base_env()`, `get_env()`: Lazily bootstraps the Alycante ORM on the first request and scopes `Environment` to the session user.
- `api/urls.py` — `urlpatterns`, `refresh_urlpatterns()`, `_reset_url_resolver_state()`: Exposes `route_registry.as_django_urls()` under `/api/` and clears Django's URL resolver caches when routes change at runtime.

## Architecture & Data Flow

### 1. In-Memory Registries

All HTTP and UI metadata is held in module-level singleton registries that are populated during addon loading and rebuilt when modules are installed, upgraded, or uninstalled:

1. `route_registry` (`alycante/http/registry.py`): Maps unique route `name` strings to `RouteDefinition(path, view, name, module, methods)`. `register()` strips leading slashes and enforces a trailing slash on non-empty paths.
2. `page_registry` & `page_extension_registry` (`alycante/http/pages.py`): Holds `PageDefinition` entries for base pages (parsed from TSX `pageDefinition` exports) and `PageExtensionDefinition` entries for extension views (`inherit` set).
3. `view_menu_registry` (`alycante/http/pages.py`) vs `menu_registry` (`alycante/http/menu.py`):
   - `view_menu_registry` holds raw `ViewMenuDefinition` rows parsed from `menus.yaml` (`entry_id`, `addon`, `name`, `parent_id`, `page`, `sequence`).
   - `menu_registry` holds bound `MenuDefinition` entries enriched with `frontend_path`, `api_route`, and `route_name` resolved from `page_registry`.
4. `style_registry` (`alycante/http/styles.py`): Holds `StyleDefinition(addon, path, href)` entries from each addon's `__manifest__.py` `styles` list.

### 2. Model API Prefix & Django Path Conversion

When a `list`, `kanban`, `calendar`, or `form` (including `detail`) page declares a `model` without an explicit `api_prefix` or `api_route`:

1. `api_prefix_from_model(model_name)` splits `model_name` on `.` into `(module, model)` and pluralizes the model segment via `_pluralize()`:
   - Ends with consonant + `y` → `ies` (e.g. `category` → `categories`).
   - Ends with `ss`, `x`, `z`, `ch`, `sh` → `es`.
   - Ends with `s` → unchanged (e.g. `users` → `users`).
   - Otherwise appends `s` (e.g. `demo.contact` → `demo/contacts`).
2. `api_route_for_page(page_type, api_prefix)` generates:
   - `list`, `kanban`, or `calendar`: `/api/{api_prefix}/` (e.g. `/api/demo/contacts/`).
   - `form` (or `detail`, normalized to `form`): `/api/{api_prefix}/<id>/` (e.g. `/api/demo/contacts/<id>/`).
3. `_django_path(api_route)` in `alycante/http/binding.py` strips the leading `/api/` prefix and converts `<id>` into `<int:record_id>` so Django's URL resolver passes `record_id: int` to `ModelDetailView` methods (e.g. `/api/demo/contacts/<id>/` → `demo/contacts/<int:record_id>/`).

### 3. Binding & Runtime Rebinding

`bind_pages_and_menus(addon_names, env=..., overlay_db=...)` orchestrates view and route registration:

1. Calls `load_view_registries(addon_names, env=env, overlay_db=overlay_db)`, which parses TSX `pageDefinition` files, resolves extension inheritance chains, merges extension metadata onto base pages, loads `menus.yaml` into `view_menu_registry`, optionally overlays DB `core.page` edits (`merge_db_pages(env)`), and calls `load_style_registries(addon_names)`.
2. Calls `_bind_crud_routes()`:
   - Iterates over `page_registry.items()` for pages with `model` and `type in MODEL_PAGE_TYPES` (`{"list", "form", "kanban", "calendar"}`).
   - Skips `kanban` and `calendar` pages if a `list` page is already registered for the same `api_route` (`_has_list_page_for_route`), and skips any route whose path is already registered by a custom controller (`_route_path_is_registered`).
   - Dynamically subclasses `ModelListCreateView` (`BoundListView_<safe_page_id>`) for `list`/`kanban`/`calendar` pages or `ModelDetailView` (`BoundDetailView_<safe_page_id>`) for `form` pages, setting `model_name`, `fields`, and `search_filters`.
   - For every `list` page with a model, also creates a `BoundUnlinkView_<safe_page_id>` subclassing `ModelUnlinkView` and registers `POST /api/{api_prefix}/unlink/` under route name `{page.page_id}.unlink`.
3. Calls `_bind_menus(env=env)`:
   - Resolves each `ViewMenuDefinition` against `page_registry` to populate `frontend_path`, `api_route`, and `route_name`.
   - Special case in `_resolve_frontend_path()`: for `core.parameters` when `:id` is in `page.path` and `env` is available, replaces `:id` with the first `core.parameters` record's database ID.

When modules are installed, upgraded, or uninstalled—or when a `core.page` row is updated in the UI—the runtime updates routes without restarting the process:
- `rebind_pages_and_menus(addon_names, env=env)` preserves static `@route` controller routes (filtering out routes where `_is_bound_model_route(route)` is true), clears `menu_registry`, and re-runs `bind_pages_and_menus(addon_names, env=env, overlay_db=True)`.
- `refresh_addon_pages_and_menus(addon_name, env=env)` and `unregister_addon_views(addon_name)` incrementally update a single addon's pages, routes, and menus, then call `_refresh_django_urls()` (`api.urls.refresh_urlpatterns()`), which mutates `api.urls.urlpatterns[:]` in place, resets `URLResolver` caches on `config.urls`, and calls `django.urls.clear_url_caches()`.

### 4. Request Lifecycle, Middleware & Error Mapping

Every HTTP request flows through two Alycante middlewares declared in `config/settings.py`:

1. `AlycanteLocaleMiddleware` (`alycante/http/middleware.py`):
   - Reads `Accept-Language`, normalizes the primary language code via `normalize_language_code()`, or falls back to `default_language_from_parameters()`.
   - Activates Django translation for the request and deactivates it in `finally`, followed by `rollback_open_transaction()`.
2. `AlycanteTransactionMiddleware` (`alycante/http/middleware.py`):
   - Stores the active `HttpRequest` via `set_current_request(request)`.
   - Calls `env = get_env()`, which triggers `api.alycante.get_env()`:
     - Lazily initializes the base ORM environment (`get_base_env()`) on the first request if not already bootstrapped.
     - Scopes the environment to the session user via `env_for_uid(base, get_request_uid(request))`.
   - Executes `env.cr.rollback()` before dispatching the view to clear any stale transaction state on the shared connection.
   - In `finally`, calls `rollback_open_transaction(env.cr)` and `set_current_request(None)`. Because ORM `create`/`write`/`unlink` commit their own operations when complete, rolling back in `finally` ensures failed requests never leave PostgreSQL `idle in transaction`.
3. `orm_error_response(exc)` (`alycante/http/views.py`):
   - Converts ORM exceptions into JSON `{"error": str(exc)}` responses:
     - `AccessError` → `403 Forbidden`
     - `ValidationError` → `400 Bad Request`
     - `MissingError` → `404 Not Found`
     - `AlycanteError` (base) → `400 Bad Request`

## Invariants & Gotchas

- **Route name uniqueness**: `route_registry.register()` raises `AlycanteError` if a route `name` is already registered. Custom controllers and base `pageDefinition.id` values must never collide.
- **Custom controllers take precedence over auto-CRUD**: `_register_model_page_route()` checks `_route_path_is_registered(page.api_route)` before registering a bound view. Because `@route` controllers are imported during `load_addon()` before `bind_pages_and_menus()` runs, an explicit controller on the same path wins.
- **`_is_bound_model_route()` relies on `__module__`**: `rebind_pages_and_menus()` identifies auto-generated CRUD views by checking `view.__module__ == "alycante.http.binding"` and `issubclass(view, (ModelListCreateView, ModelDetailView, ModelUnlinkView))`. Custom controllers that subclass `ModelListCreateView` inside `addons/<slug>/controllers/*.py` have a different `__module__` and are preserved as static routes.
- **URL resolver cache invalidation**: Modifying `route_registry` after Django has served a request will not take effect unless `api.urls.refresh_urlpatterns()` is called. Always use `refresh_addon_pages_and_menus()`, `unregister_addon_views()`, or call `refresh_urlpatterns()` after `rebind_pages_and_menus()`.
- **Bootstrap recursion guard**: `api.alycante.get_base_env()` raises `RuntimeError` if `get_env()` is called recursively while `_bootstrapping` is true, or during Django migration commands (`migrate`, `makemigrations`, etc.).

## How to Extend or Modify

- **Adding a new auto-bound route per page**:
  1. Define the DRF view class in `alycante/http/views.py`.
  2. Add a factory helper `_create_<kind>_view(page: PageDefinition)` in `alycante/http/binding.py` that sets `attrs["__module__"] = __name__`.
  3. Include the new base class in `_is_bound_model_route()` in `alycante/http/binding.py` so `rebind_pages_and_menus()` cleans it up on reload.
  4. Register the `RouteDefinition` inside `_register_model_page_route()`.
- **Customizing pluralization or prefix generation**:
  - Update `_pluralize()` or `api_prefix_from_model()` in `alycante/http/pages.py`, or set an explicit `api_prefix` / `api_route` on the page's `pageDefinition` in TSX.
- **See also**: [`./routing-and-registries.md`](./routing-and-registries.md), [`./generic-views-and-endpoints.md`](./generic-views-and-endpoints.md), [`../pages-and-views/page-definition.md`](../pages-and-views/page-definition.md), and [`../architecture/bootstrap-and-django-bridge.md`](../architecture/bootstrap-and-django-bridge.md).
