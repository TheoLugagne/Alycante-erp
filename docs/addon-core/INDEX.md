# Addon `core` — Documentation Index

## Overview

The `core` addon (`alycante/addons/core/`) is the foundational system module of Alycante (`depends: []`). It is always installed first (`ensure_core_installed()`) and provides:
1. **Authentication, Users, Groups, Access Control & Instance Parameters**: `core.users`, `core.groups`, `core.model.access`, `core.parameters`, session auth controllers (`/api/auth/*`), seed data (`users.yaml`, `groups.yaml`, `permissions.yaml`), and user/permission/settings UI views.
2. **System Metadata Models, Module Lifecycle & Admin UI**: `core.module`, `core.module.installation`, `core.model`, `core.field`, `core.page`, `core.page.list.column`, `core.menu.entry`, metadata/module/health HTTP controllers, and technical administration views.

Primary directories and entry points:
- `alycante/addons/core/__manifest__.py` — Declares all 20 core TSX pages, `views/menus.yaml`, stylesheets (`styles/modules.css`, `styles/parameters.css`, `styles/auth.css`), and seed data files.
- `alycante/addons/core/models/` — Defines metadata models (`__init__.py`) and imports `users.py`, `groups.py`, and `parameters.py`.
- `alycante/addons/core/controllers/` — HTTP endpoints for `auth.py`, `health.py`, `metadata.py`, and `modules.py`.
- `alycante/addons/core/views/` — React TSX views for login/register/profile, parameters, users, groups, access rules, modules, models, fields, pages, and menus.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./users-groups-and-parameters.md`](./users-groups-and-parameters.md) | `core.users` (authentication, password hashing/upgrade, `is_superuser`, `groups` m2m), `core.groups`, `core.model.access` (`perm_read`, `perm_write`, `perm_create`, `perm_unlink`), `core.parameters` (`_ensure_default_parameters`), seed YAML files, and auth/user/group/parameters TSX views. | Modifying authentication flows, password verification, user/group schemas, RBAC permissions (`core.model.access`), instance parameters, or the expandable `Parameters.tsx` settings shell. |
| [`./metadata-models.md`](./metadata-models.md) | `core.module`, `core.module.installation`, `core.model`, `core.field`, `core.page`, `core.page.list.column`, `core.menu.entry`, `core` controllers (`health.py`, `modules.py`, `metadata.py`, `auth.py`), and technical admin views (`ModulesList.tsx`, `ModuleForm.tsx`, `ModelsList.tsx`, `ModelForm.tsx`, `PagesList.tsx`, `PageForm.tsx`, `MenusList.tsx`, `FieldsList.tsx`). | Working on module installation/catalog UI, model/field/page/menu introspection tables, list column customization persistence, or `/api/modules/` and `/api/models/<model>/` endpoints. |
