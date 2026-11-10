# Repository Layout & Addon Dependency Graph

## Purpose & Scope

This document maps the directory structure of the Alycante repository, explains how addon directories are discovered across `ALYCANTE_ADDONS_PATH` and `CUSTOM_ADDONS_PATH`, details the dependency graph of the 10 built-in addons, and outlines the backend and frontend test suites.

## Key Files & Symbols

- `alycante/modules/registry.py`
  - `get_addons_root() -> Path`: Resolves `ALYCANTE_ADDONS_PATH` (default `alycante/addons`) relative to project root; raises `AlycanteError` if missing.
  - `get_custom_addons_root() -> Path | None`: Resolves `CUSTOM_ADDONS_PATH` when set and existing on disk.
  - `get_addons_roots() -> list[Path]`: Returns `[primary_root, custom_root]` in priority order.
  - `get_addon_root(addon_name: str) -> Path`: Searches `get_addons_roots()` in order and returns the first directory containing `<addon_name>/__manifest__.py`.
  - `addons_from_env() -> list[str] | None`: Parses comma-separated `ALYCANTE_ADDONS` filter from `.env`.
  - `discover_addons(addon_names=None) -> list[str]`: Expands transitive `depends` from `__manifest__.py` and returns slugs in topological load order via `_resolve_addon_load_order()`.
- `frontend/scripts/generateAddonModules.mjs` & `frontend/vite.addons.ts`
  - Mirrors `getAddonsRoots()` in Node.js to generate `frontend/src/generated/addonModules.ts` and configure Vite `@addons/<slug>` path aliases in `frontend/vite.config.ts`.

## Architecture & Data Flow

### Complete Directory Tree

```text
Alycante/
├── .env.example                 # Template for root .env configuration
├── manage.py                    # Django management CLI entry point
├── pyproject.toml               # Python package metadata, dependencies, pytest config, alycante-modules script
├── requirements.txt             # Pip requirements mirror
├── config/                      # Django project configuration
│   ├── settings.py              # Reads .env; configures Django, DRF, CORS, sessions, and ALYCANTE_* settings
│   ├── urls.py                  # Root URLconf mounting api.urls under /api/
│   ├── wsgi.py                  # WSGI entry point for production servers (e.g. Gunicorn)
│   └── asgi.py                  # ASGI entry point
├── api/                         # Django <-> Alycante ORM bridge app
│   ├── apps.py                  # ApiConfig (imports api.alycante on ready)
│   ├── alycante.py              # Lazy get_base_env(), get_env(), should_bootstrap_orm(), reset_env()
│   ├── urls.py                  # Dynamic urlpatterns from route_registry + refresh_urlpatterns()
│   └── views.py                 # Re-exports HealthView
├── alycante/                    # Core framework package
│   ├── __init__.py              # bootstrap() entry point
│   ├── exceptions.py            # AlycanteError, ValidationError, AccessError, MissingError
│   ├── sql_db.py                # Thread-local psycopg2 Connection, Cursor, terminate_stale_backends()
│   ├── filestore.py             # SHA-256 content-addressed FileStore under {DATA_DIR}/{DB_NAME}/
│   ├── i18n.py                  # Backend gettext translation helpers (_)
│   ├── models.py                # Convenience re-export of Model
│   ├── fields.py                # Convenience re-export of fields and validation rules
│   ├── decorators/              # Method decorators (@depends, @onchange)
│   │   ├── _markers.py          # DEPENDS_FIELDS, ONCHANGE_FIELDS attribute constants
│   │   ├── depends.py           # @depends(*field_names) and get_depends_fields()
│   │   └── onchange.py          # @onchange(*field_names) and get_onchange_fields()
│   ├── orm/                     # Custom PostgreSQL ORM
│   │   ├── models.py            # MetaModel, Model, ModelRegistry, Recordset
│   │   ├── environments.py      # Environment (cr, uid, context, registry, cache, su, with_user, sudo)
│   │   ├── commands.py          # CRUD SQL execution (create, search, read, write, unlink, name_get, Command)
│   │   ├── tables.py            # TableManager (init_registry, sync_registry, drop_addon_tables)
│   │   ├── fields.py            # Base Field and Rule classes (RequiredRule, MaxLengthRule, InListRule, UniqueRule)
│   │   ├── fields_textual.py    # Char (with max_length, password), Text
│   │   ├── fields_richtext.py   # Html (sanitized on write), Markdown
│   │   ├── fields_numerics.py   # Integer, Float
│   │   ├── fields_boolean.py    # Boolean
│   │   ├── fields_temporal.py   # Date, Datetime, Time
│   │   ├── fields_selection.py  # Selection
│   │   ├── fields_relational.py # Many2One, One2One, One2Many, Many2Many, RelationTableSpec, validate_relational_fields()
│   │   ├── filestore.py         # ORM integration for filestore="..." fields and legacy column migration
│   │   ├── compute.py           # DependsPath, RemoteComputeSpec, validate_computed_fields(), recompute_fields()
│   │   ├── inheritance.py       # Extension, classical, and delegation inheritance resolution
│   │   ├── domains.py           # Prefix Polish domain parser, build_domain_query(), parse_order()
│   │   ├── access.py            # Model ACL (core.model.access) and record ownership (user_id, group_id)
│   │   └── onchange.py          # Draft recordset (DRAFT_NEW_ID = -1) and run_onchange()
│   ├── modules/                 # Addon discovery and lifecycle
│   │   ├── registry.py          # Manifest loader, dependency graph, load_addon(), reload_addon()
│   │   ├── installation.py      # install_module(), upgrade_module(), uninstall_module(), sync_available_modules()
│   │   ├── data_loader.py       # YAML seed data loader (yaml_ref, noupdate, {ref: ...})
│   │   └── metadata_sync.py     # Syncs models, fields, pages, list columns, and menus into core.* tables
│   ├── http/                    # HTTP registries, page/menu parsers, and DRF views
│   │   ├── env.py               # Pluggable get_env() / set_env_provider()
│   │   ├── request_context.py   # Thread-local active HttpRequest
│   │   ├── middleware.py        # AlycanteLocaleMiddleware, AlycanteTransactionMiddleware
│   │   ├── auth.py              # Session authentication helpers (login_user, logout_user, get_request_uid)
│   │   ├── routing.py           # @route decorator for custom addon controllers
│   │   ├── registry.py          # RouteRegistry (converts routes to Django URLPatterns)
│   │   ├── pages.py             # TSX pageDefinition parser, view inheritance, PageRegistry
│   │   ├── menu.py              # menus.yaml parser and MenuRegistry
│   │   ├── styles.py            # StyleRegistry for manifest CSS files
│   │   ├── binding.py           # bind_pages_and_menus(), auto-CRUD DRF view generation
│   │   ├── metadata.py          # Live ORM field & form_triggers introspection
│   │   ├── views.py             # ModelListCreateView, ModelDetailView, ModelUnlinkView, ModelOnchangeView, etc.
│   │   └── locale_utils.py      # Language code normalization and core.parameters lookup
│   ├── tools/                   # Shared utilities
│   │   ├── html_sanitize.py     # Bleach-based sanitize_html() shared by Html fields
│   │   └── password.py          # Django PBKDF2 password hashing wrapper
│   ├── cli/                     # Command-line interface
│   │   ├── _env.py              # Headless get_cli_env() bootstrap
│   │   └── modules.py           # alycante-modules CLI (list, sync, install, upgrade, uninstall)
│   └── addons/                  # Built-in addons (default ALYCANTE_ADDONS_PATH)
│       ├── core/                # Mandatory platform addon (users, groups, modules, pages, menus, parameters, ACL)
│       ├── demo/                # Sample contacts & employees addon
│       ├── project/             # Projects, tasks, milestones, statuses, tags
│       ├── budget/              # Budget accounts, envelopes, transactions, recurring payments
│       ├── calendar/            # Events, event types, and external calendar sources
│       ├── document/            # Filestore-backed documents (HTML/Markdown/Text) and slash commands
│       ├── workspace/           # Notion-like workspaces, wiki links, properties, templates, embedded DBs, graph
│       ├── document_pdf/        # Extends document.document with PDF upload/viewer support
│       ├── workspace_pdf/       # Bridges document_pdf into the workspace browser UI
│       └── project_workspace/   # Bridges project and workspace (links projects <-> workspaces, embedded task DBs)
├── addons/                      # Optional instance-specific addons directory (CUSTOM_ADDONS_PATH)
├── cli/                         # Convenience wrapper script (cli/alycante_modules.py)
├── setup/                       # Bash & Python operational scripts (install.sh, deploy.sh, run.sh, run-cli.sh, shell.sh)
├── frontend/                    # React 19 + Vite 8 + TypeScript SPA
│   ├── package.json             # Scripts (dev, build, generate:addons, test, lint) and dependencies
│   ├── vite.config.ts           # Vite config, /api proxy, @addons/* aliases, Vitest config
│   ├── vite.addons.ts           # Addon root resolution for Vite
│   ├── vite.addonModulesPlugin.ts # Vite plugin watching addon views/styles
│   ├── scripts/
│   │   └── generateAddonModules.mjs # Emits src/generated/addonModules.ts
│   ├── src/
│   │   ├── main.tsx             # React entry point
│   │   ├── App.tsx              # Dynamic router, auth gate, layout shell
│   │   ├── generated/           # Auto-generated addonModules.ts (gitignored/regenerated)
│   │   ├── i18n/                # i18next setup and en/fr JSON locales
│   │   └── core/                # Core UI framework (ModelListPage, ModelFormPage, fields, search, kanban, calendar, etc.)
│   └── tests/                   # Vitest unit & component tests
├── tests/                       # Backend pytest suite (conftest.py + test_*.py)
└── docs/                        # Progressive Discovery Documentation
```

### Addon Path Resolution (`ALYCANTE_ADDONS_PATH` & `CUSTOM_ADDONS_PATH`)

Addon roots are resolved identically by Python (`alycante/modules/registry.py`) and Node.js (`frontend/scripts/generateAddonModules.mjs`, `frontend/vite.addons.ts`):

1. **Primary root (`ALYCANTE_ADDONS_PATH`)**: Defaults to `alycante/addons` relative to the repository root. Must exist on disk or `get_addons_root()` raises `AlycanteError`.
2. **Custom root (`CUSTOM_ADDONS_PATH`)**: Optional second directory (e.g. `addons`). Included in `get_addons_roots()` only when non-empty and the directory exists on disk.
3. **Priority & shadowing**: `get_addon_root(slug)` iterates `get_addons_roots()` in order `[primary, custom]`. If the same addon slug exists in both directories, **the primary path (`ALYCANTE_ADDONS_PATH`) wins**.
4. **Slug filtering (`ALYCANTE_ADDONS`)**: When `ALYCANTE_ADDONS` is empty in `.env`, all subdirectories containing `__manifest__.py` across both roots are discoverable. When set to a comma-separated list (e.g. `core,demo`), only those slugs (and their dependencies when explicitly loaded) are considered discoverable at startup.

### Built-In 10-Addon Dependency Graph

All 10 built-in addons live under `alycante/addons/`:

```mermaid
flowchart TD
  core["core (v1.2.1)\ndepends: []"]
  demo["demo (v1.1.0)\ndepends: [core]"]
  project["project (v1.3.0)\ndepends: [core]"]
  budget["budget (v1.0.0)\ndepends: [core]"]
  calendar["calendar (v1.0.0)\ndepends: [core]"]
  document["document (v2.1.0)\ndepends: [core]"]
  workspace["workspace (v2.2.0)\ndepends: [core, document]"]
  document_pdf["document_pdf (v1.0.0)\ndepends: [document]"]
  workspace_pdf["workspace_pdf (v1.0.0)\ndepends: [document_pdf, workspace]"]
  project_workspace["project_workspace (v1.0.0)\ndepends: [project, workspace]"]

  core --> demo
  core --> project
  core --> budget
  core --> calendar
  core --> document
  core --> workspace
  document --> workspace
  document --> document_pdf
  document_pdf --> workspace_pdf
  workspace --> workspace_pdf
  project --> project_workspace
  workspace --> project_workspace
```

| Addon Slug | Name & Version | `depends` | Key Models / Extensions | Purpose |
|------------|----------------|-----------|-------------------------|---------|
| `core` | Core `1.2.1` | `[]` | `core.users`, `core.groups`, `core.module`, `core.module.installation`, `core.model`, `core.field`, `core.page`, `core.page.list.column`, `core.menu.entry`, `core.model.access`, `core.parameters` | Mandatory platform foundation: authentication, RBAC groups & model ACLs, module catalog, UI metadata, instance parameters |
| `demo` | Demo `1.1.0` | `["core"]` | `demo.contact` (+ extension), `demo.employee` (`_inherits` delegation) | Reference implementation showcasing fields, extension/delegation inheritance, view extensions, and seed data |
| `project` | Project `1.3.0` | `["core"]` | `project.project`, `project.task`, `project.status`, `project.tag`, `project.milestone` | Project management with kanban/list/form views, task dependencies, milestones, and statuses |
| `budget` | Budget `1.0.0` | `["core"]` | `budget.account`, `budget.envelope`, `budget.envelope.period`, `budget.transaction`, `budget.recurring.payment` | Household budget tracking: accounts & savings, envelopes, exact transactions, and recurring payments |
| `calendar` | Calendar `1.0.0` | `["core"]` | `calendar.event`, `calendar.event.type`, `calendar.source` | Events with a stored recurrence rule expanded for a visible window, colored event types, and external ICS sources synced by URL |
| `document` | Document `2.1.0` | `["core"]` | `document.document`, `document.slash.command` | Standalone rich documents (HTML, Markdown, Text stored in filestore) and reusable editor slash commands |
| `workspace` | Workspace `2.2.0` | `["core", "document"]` | `workspace.workspace`, `workspace.template`, `workspace.property.definition`, `workspace.property.value`, `workspace.link`, `workspace.favorite`, `workspace.page.view`, `workspace.embedded.database`, extends `document.document` | Hierarchical document workspaces, wiki links (`[[...]]`), graph view, custom properties, templates, and embedded databases |
| `document_pdf` | Document PDF `1.0.0` | `["document"]` | Extends `document.document` (`content_type` adds `"pdf"`) | Adds PDF upload API (`/api/document/pdf/...`) and PDF viewer to standalone documents |
| `workspace_pdf` | Workspace PDF `1.0.0` | `["document_pdf", "workspace"]` | Controller + view extensions (`WorkspaceBrowserExtension`, `WorkspacePdfViewer`) | Integrates PDF upload and inline viewing into the workspace browser |
| `project_workspace` | Project Workspace `1.0.0` | `["project", "workspace"]` | Extends `project.project` and `workspace.workspace` | Bridge module linking projects and workspaces and enabling project task embedded databases |

### Test Layout

- **Backend (`tests/`)**: Configured in `pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["."]`) with `tests/conftest.py` bootstrapping minimal Django settings (`django.setup()`). Contains unit and integration tests for the ORM (`test_compute.py`, `test_onchange.py`, `test_domains.py`, `test_model_inheritance.py`, `test_relational_*.py`, `test_orm_filestore.py`, `test_access.py`, `test_sql_db.py`), module lifecycle (`test_modules_sync_install.py`, `test_data_loader.py`), HTTP/views (`test_page_*.py`, `test_list_*.py`, `test_calendar_page.py`), and addons (`test_workspace_*.py`, `test_document_*.py`, `test_project_*.py`, `test_calendar_models.py`, `test_calendar_occurrences.py`, `test_calendar_ics.py`).
- **Frontend (`frontend/tests/`)**: Configured in `frontend/vite.config.ts` (`test.include = ['tests/**/*.test.ts', 'tests/**/*.test.tsx']`, `setupFiles = ['tests/setupI18n.ts']`). Mirrors `frontend/src/` with `frontend/tests/core/` (fields, search, domain, listColumns, viewInheritance, components, `calendarView.test.ts`), `frontend/tests/workspace/`, `frontend/tests/document_pdf/`, and `frontend/tests/workspace_pdf/`.

## Invariants & Gotchas

- **Dynamic import namespace**: Addon Python modules are loaded via `importlib.util.spec_from_file_location` under synthetic module names `alycante.loaded_addons.<slug>.models...` and `alycante.loaded_addons.<slug>.controllers...` (not standard `import alycante.addons.<slug>`). When an addon is reloaded or uninstalled, `_purge_addon_modules(slug)` purges `alycante.loaded_addons.<slug>.*` from `sys.modules`.
- **Vite `@addons/<slug>` aliases exclude `core`**: In `frontend/vite.config.ts`, `addonAliases()` creates `@addons/<slug>` -> `<addonRoot>/<slug>/views` and `@addons/<slug>/styles` -> `<addonRoot>/<slug>/styles` for all non-`core` addons.
- **Bridge addons pattern**: Cross-domain integrations (such as `project_workspace` and `workspace_pdf`) are implemented as dedicated bridge addons declaring both parent addons in `depends` rather than coupling `project`, `workspace`, or `document_pdf` directly.

## How to Extend or Modify

- **Add a new addon**:
  1. Create `<addons_root>/<slug>/__manifest__.py` with `manifest = {"name": ..., "version": "1.0.0", "depends": ["core", ...]}`.
  2. Add `models/`, `views/`, `controllers/`, `styles/`, and `data/` as needed (see [`../modules/INDEX.md`](../modules/INDEX.md)).
  3. Run `cd frontend && npm run generate:addons` so Vite registers any new TSX views or CSS files.
  4. Sync and install via `./setup/run-cli.sh sync && ./setup/run-cli.sh install <slug>`.
