# Alycante Documentation

Alycante is a modular SaaS framework: a custom Python ORM on PostgreSQL, Django/DRF as a thin HTTP bridge, and a React/Vite frontend shell. Business data flows through the Alycante ORM — not the Django ORM.

For local setup (Python venv, PostgreSQL, `runserver`, Vite), see the [project README](../README.md).

## Documentation map

### Module authoring

| Document | Description |
|----------|-------------|
| [Creating a module](creating-a-module.md) | End-to-end tutorial: build an addon from scratch (based on `demo`) |
| [Manifest reference](manifest.md) | Formal schema for `__manifest__.py` |
| [Models](guides/models.md) | ORM models inside addons |
| [Views and pages](guides/views-and-pages.md) | React TSX, `pageDefinition`, auto CRUD |
| [Menus](guides/menus.md) | `menus.yaml` and navigation |
| [Controllers](guides/controllers.md) | Custom HTTP endpoints with `@route` |
| [Seed data](guides/seed-data.md) | YAML data files on install/upgrade |

### Architecture and features

| Document | Description |
|----------|-------------|
| [Overview](architecture/overview.md) | Stack, startup sequence, dev workflow |
| [ORM](architecture/orm.md) | Models, Recordset CRUD, schema sync |
| [HTTP and API](architecture/http-and-api.md) | Routes, registries, auto CRUD binding |
| [Frontend](architecture/frontend.md) | React shell, page discovery, menus |
| [Module lifecycle](architecture/module-lifecycle.md) | Install, upgrade, uninstall, catalog |
| [Django bridge](architecture/django-bridge.md) | `api/`, dynamic URLs, bootstrap |

### Operations

| Document | Description |
|----------|-------------|
| [Configuration](configuration.md) | `.env` variables and their effects |
| [Setup scripts](setup-scripts.md) | `setup/install.sh`, `deploy.sh`, and `shell.sh` |
| [CLI](cli.md) | Command-line module management |

## Recommended reading order

**New addon author**

1. [Creating a module](creating-a-module.md)
2. [Manifest reference](manifest.md)
3. [Models](guides/models.md) → [Views and pages](guides/views-and-pages.md) → [Menus](guides/menus.md)
4. [Module lifecycle](architecture/module-lifecycle.md) (install your addon)
5. [Overview](architecture/overview.md) when you need the big picture

**Operator / DevOps**

1. [Configuration](configuration.md)
2. [Setup scripts](setup-scripts.md)
3. [CLI](cli.md)
4. [Module lifecycle](architecture/module-lifecycle.md)
5. [Django bridge](architecture/django-bridge.md)

**Frontend contributor**

1. [Frontend](architecture/frontend.md)
2. [Views and pages](guides/views-and-pages.md)
3. [HTTP and API](architecture/http-and-api.md)

## Reference addons

| Addon | Path (default) | Role |
|-------|----------------|------|
| `core` | `alycante/addons/core/` | Platform: users, module catalog, menus/pages/styles API |
| `demo` | `alycante/addons/demo/` | Minimal business addon: `demo.contact` CRUD |

Custom instance addons typically live under `CUSTOM_ADDONS_PATH` (default: `addons/`).

## Planned features

These are modeled or stubbed but not fully wired yet:

- **Auth / permissions** — `core.permission` and `core.model.access` models exist; API views are currently public
- **Celery / Redis** — mentioned in `.env.example` only
