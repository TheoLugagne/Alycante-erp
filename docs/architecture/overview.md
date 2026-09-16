# Architecture overview

Alycante is deployed **one instance per customer**: a dedicated server and PostgreSQL database. Business modules install on top of a mandatory `core` platform module.

## Stack

| Layer | Technology | Role |
|-------|------------|------|
| ORM | Custom Python (`alycante/orm/`) | Models, CRUD, schema sync |
| Module system | `alycante/modules/` | Discovery, load, install lifecycle |
| HTTP | Django 5 + DRF | REST API bridge (not Django ORM for business data) |
| Frontend | React 19 + Vite + TypeScript | Shell UI, dynamic routes from addons |
| Database | PostgreSQL | Relational records and metadata |
| Filestore | Local files (`DATA_DIR`) | Content-addressed document bodies |
| Config | `.env` at project root | DB, addon paths, Django settings, data directory |

## Repository layout

```
Alycante/
├── manage.py              # Django entry
├── config/                # Django settings, WSGI
├── api/                   # ORM bridge, dynamic URL builder
├── frontend/              # React shell (Vite, generated addon module map)
│   └── src/generated/     # addonModules.ts from .env (npm run generate:addons)
├── alycante/
│   ├── __init__.py        # bootstrap()
│   ├── orm/               # Custom ORM
│   ├── modules/           # Addon loader + installation
│   ├── http/              # Routes, pages, menus, styles, DRF views
│   └── addons/            # default ALYCANTE_ADDONS_PATH (core, demo, …)
├── addons/                # optional CUSTOM_ADDONS_PATH (instance modules)
├── filestore/             # instance filestore (gitignored; see DATA_DIR)
├── cli/                   # CLI wrapper scripts
└── docs/                  # This documentation
```

## Two-process development

Full-stack development runs **two servers**:

| Process | Command | URL |
|---------|---------|-----|
| Backend | `python manage.py runserver` | http://127.0.0.1:8000 |
| Frontend | `cd frontend && npm run dev` | http://localhost:5173 |

`npm run dev` regenerates `src/generated/addonModules.ts` from `ALYCANTE_ADDONS_PATH` / `CUSTOM_ADDONS_PATH`, then starts Vite.

Vite proxies `/api` to Django. The browser talks to Vite; API calls reach the ORM through Django views.

## Startup sequence

```mermaid
sequenceDiagram
  participant Django
  participant Bootstrap as bootstrap()
  participant PG as PostgreSQL
  participant Reg as Registries
  participant Addons

  Django->>Bootstrap: get_env() on first URL import
  Bootstrap->>PG: db_connect()
  Bootstrap->>Addons: load_addon core
  Bootstrap->>PG: sync_registry tables
  Bootstrap->>PG: sync_available_modules catalog
  Bootstrap->>Addons: load installed addons
  Bootstrap->>Reg: bind_pages_and_menus
  Bootstrap->>Reg: route_registry + page_registry + menu_registry + style_registry
  Django->>Reg: as_django_urls()
```

Key entry point: `alycante.bootstrap()` in `alycante/__init__.py`.

Default behavior (no explicit addon list):

1. Load `core` and sync schema
2. Sync disk manifests → `core.module` table
3. Ensure `core` installation record
4. Load all **installed** addons that are also **discoverable**
5. Re-sync schema and bind HTTP registries (if Django is active)

## Data flow (typical CRUD request)

```mermaid
flowchart LR
  Browser --> Vite
  Vite -->|"/api/demo/contacts/"| Django
  Django --> DRFView[BoundListView]
  DRFView --> Env[get_env]
  Env --> ORM[Recordset search/read]
  ORM --> PG[(PostgreSQL)]
```

Business tables (`demo_contact`, `core_*`, …) are created by Alycante `sync_registry`, **not** by `python manage.py migrate`.

Django `migrate` only creates Django-internal tables (contenttypes, etc.).

PostgreSQL is not the only persistence layer: `document.document` bodies (`content_html` / `content_markdown` / `content_text`) live in the on-disk filestore. The table stores `content_location` (a relative SHA-256 path) plus metadata; the editor and REST API still read and write strings. Other Html/Markdown fields (slash commands, bios, …) remain PostgreSQL `TEXT`. See [Configuration — Data directory](../configuration.md#data-directory) and [Models — Filestore fields](../guides/models.md#filestore-fields-filestore).

## Addon anatomy

Each addon under a configured addons path (`ALYCANTE_ADDONS_PATH` or `CUSTOM_ADDONS_PATH`):

| Folder | Purpose |
|--------|---------|
| `__manifest__.py` | Metadata: name, depends, pages, menus, styles, data |
| `models/` | ORM model classes |
| `controllers/` | Optional custom `@route` endpoints |
| `views/` | React TSX + `menus.yaml` |
| `styles/` | Optional CSS (manifest `styles[]`) |
| `data/` | Optional YAML seed files |

See [Creating a module](../creating-a-module.md).

## Feature status

| Feature | Status |
|---------|--------|
| Custom ORM + PostgreSQL | OK |
| Addon load / install / upgrade / uninstall | OK |
| Auto CRUD from page definitions | OK |
| Dynamic menus, pages, and styles API | OK |
| React shell with lazy page/style loading | OK |
| Module catalog (UI + CLI + API) | OK |
| Auth / permissions enforcement | Planned |
| Celery / background jobs | Planned |

## Related docs

- [ORM](orm.md)
- [HTTP and API](http-and-api.md)
- [Frontend](frontend.md)
- [Module lifecycle](module-lifecycle.md)
- [Django bridge](django-bridge.md)
- [Configuration](../configuration.md)
