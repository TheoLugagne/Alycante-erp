# Architecture — Documentation Index

## Overview

Alycante is a single-tenant modular SaaS framework combining a custom PostgreSQL ORM (`alycante/orm/`), a manifest-driven addon system (`alycante/modules/`), a Django 5 + Django REST Framework HTTP layer (`config/`, `api/`, `alycante/http/`), an on-disk content-addressed filestore (`alycante/filestore.py`), and a React 19 + Vite + TypeScript single-page shell (`frontend/`). Primary entry points are `alycante/__init__.py` (`bootstrap`), `api/alycante.py` (`get_base_env`, `get_env`), `manage.py`, and `frontend/src/main.tsx`.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./overview.md`](./overview.md) | Stack layers, two-process dev workflow, startup sequence, end-to-end CRUD and filestore data flow, addon anatomy, and feature status. | Understanding how the backend, ORM, filestore, and React SPA fit together before making cross-cutting changes. |
| [`./bootstrap-and-django-bridge.md`](./bootstrap-and-django-bridge.md) | `alycante.bootstrap()`, `api/alycante.py` (`get_base_env`, `should_bootstrap_orm`, `_SKIP_ORM_BOOTSTRAP_COMMANDS`, `_bootstrapping` guard), `api/urls.py` (`refresh_urlpatterns`), `config/settings.py`, `AlycanteTransactionMiddleware`, `terminate_stale_backends`, thread-local connections, and PostgreSQL session timeouts. | Debugging startup hangs, URL routing after module install/upgrade, transaction leaks, schema locks, or Django management commands fighting the custom ORM. |
| [`./repository-layout.md`](./repository-layout.md) | Complete directory tree, addon path resolution (`ALYCANTE_ADDONS_PATH`, `CUSTOM_ADDONS_PATH`), full 10-addon dependency graph, and backend/frontend test layout. | Locating where core platform code, addon modules, frontend build scripts, or test suites live, or adding/modifying addon dependencies. |
