# Users, Groups, Access Control & Instance Parameters

## Purpose & Scope

This part of `alycante/addons/core/` manages user identities (`core.users`), role groups (`core.groups`), model-level CRUD permissions (`core.model.access`), and singleton-style instance settings (`core.parameters`). It also provides the session authentication endpoints (`/api/auth/*`), default seed data (`users.yaml`, `groups.yaml`, `permissions.yaml`), and the extensible **Parameters** UI shell (`Parameters.tsx` + `ParametersGeneral.tsx`).

## Key Files & Symbols

- `alycante/addons/core/models/users.py` — `CoreUsers` (`_name = "core.users"`):
  - Fields: `name`, `email` (`required=True, index=True, unique=True`), `password` (`password=True`), `is_active`, `is_superuser` (`readonly=True`), `groups` (`Many2Many("core.groups")`).
  - Methods: `authenticate(env, email, password)`, `check_password(plain)`, `_get_stored_password()`, `_upgrade_legacy_password(plain, stored)`, `is_admin()`.
- `alycante/addons/core/models/groups.py` — `CoreGroups` (`_name = "core.groups"`):
  - Fields: `name` (`required=True`), `description`, `users` (`Many2Many("core.users")`), `model_access` (`One2Many("core.model.access", inverse="group_id")`).
- `alycante/addons/core/models/__init__.py` — `CoreModelAccess` (`_name = "core.model.access"`):
  - Fields: `name` (`required=True, readonly=True, unique=True`), `model_name`, `model_id` (`Many2One("core.model", required=True)`), `group_name`, `group_id` (`Many2One("core.groups", required=True)`), `perm_read` (`default=True`), `perm_write`, `perm_create`, `perm_unlink`.
  - Custom `create(vals)`: Resolves `model_id` ↔ `model_name` and `group_id` ↔ `group_name`, and auto-generates `name = f"{group_name}.{model_name}"` when omitted.
- `alycante/addons/core/models/parameters.py` — `CoreParameters` (`_name = "core.parameters"`):
  - Fields: `application_name` (`default="Alycante"`), `default_language` (`Selection([('en', 'English'), ('fr', 'Français')], default='en')`), `maintenance_mode` (`default=False`), `dark_mode` (`default=False`), `allow_registration` (`default=False`).
- `alycante/modules/installation.py` — `_ensure_default_parameters(env)`: Guarantees a default `core.parameters` row exists whenever `core` is installed or verified at startup.
- `alycante/addons/core/controllers/auth.py` — `AuthRegisterView` (`POST /api/auth/register/`), `AuthLoginView` (`POST /api/auth/login/`), `AuthLogoutView` (`POST /api/auth/logout/`), `AuthMeView` (`GET/PATCH /api/auth/me/`).
- `alycante/addons/core/data/` — Seed files:
  - `users.yaml`: Seeds `admin` (`admin@example.com`, `is_superuser: true`) and `user` (`user@example.com`, `is_superuser: false`) with `noupdate: true`.
  - `groups.yaml`: Seeds `Administration` (`users: [1]`) and `Internal` (`users: [2]`) with `noupdate: true`.
  - `permissions.yaml`: Seeds `core.model.access` rows granting `Administration` full CRUD (`perm_read`, `perm_write`, `perm_create`, `perm_unlink`) on all `core.*` models.
- `alycante/addons/core/views/` — Auth, user, group, access, and parameter views:
  - `Login.tsx` (`core.auth.login`, `/login`), `Register.tsx` (`core.auth.register`, `/register`), `Profile.tsx` (`core.auth.profile`, `/profile`).
  - `UsersList.tsx` (`core.users.list`, `/core/users`), `UserForm.tsx` (`core.users.form`, `/core/users/:id`).
  - `GroupsList.tsx` (`core.groups.list`, `/core/groups`), `GroupsForm.tsx` (`core.groups.form`, `/core/groups/:id`).
  - `ModelAccessList.tsx` (`core.model.access.list`, `/core/model/access`), `ModelAccessForm.tsx` (`core.model.access.form`, `/core/model/access/:id`).
  - `Parameters.tsx` (`core.parameters`, `/core/parameters/:id`) & `ParametersGeneral.tsx` (`core.parameters.general`, `inherit: 'core.parameters'`).

## Architecture & Data Flow

### 1. Password Storage, Verification & Legacy Hash Upgrade
1. `CoreUsers.password` is declared with `password=True`, so standard ORM `.read()` calls mask or omit the raw hash and ORM `create`/`write` hashes plaintext passwords via `alycante/tools/password.py`.
2. To verify credentials, `CoreUsers._get_stored_password()` queries `SELECT "password" FROM "core_users" WHERE id = %s` directly via `self.env.cr.cursor()`.
3. `CoreUsers.authenticate(env, email, password)` searches `core.users` under `sudo()`, verifies `is_active is True`, checks `verify_password(password, stored)`, and calls `_upgrade_legacy_password(password, stored)`. If `identify_hasher(stored)` raises `ValueError` (e.g. plaintext seed passwords like `admin` or `user` from `data/users.yaml`), it immediately re-writes the password so it is hashed in the database.

### 2. Registration, Login & Profile (`controllers/auth.py`)
- **`POST /api/auth/register/` (`AuthRegisterView`)**: Returns `403` unless `core.parameters.allow_registration` is enabled (disabled by default, editable in **Parameters → General**). Otherwise validates `name`, `email`, and `password` (`MIN_PASSWORD_LENGTH = 8`), creates an active non-superuser `core.users` record under `sudo()`, assigns the user to the `Internal` group (`core.groups`), logs the user into the Django session (`login_user(request, user.id)`), and returns `_user_profile(user)` (`id`, `name`, `email`, `is_active`, `is_superuser`, `group_ids`).
- **`POST /api/auth/login/` (`AuthLoginView`)**: Calls `CoreUsers.authenticate()`, sets the session via `login_user()`, and returns `_user_profile(user)`.
- **`GET / PATCH /api/auth/me/` (`AuthMeView`)**: Reads or updates `name`, `email`, and optional `password` for the authenticated session user.

### 3. Role-Based Access Control (`core.model.access`)
- Each `core.model.access` record pairs a `core.model` (`model_id` / `model_name`) with a `core.groups` (`group_id` / `group_name`) and four boolean flags: `perm_read`, `perm_write`, `perm_create`, `perm_unlink`.
- During YAML seed loading or API creation, `CoreModelAccess.create()` accepts either `model_name`/`group_name` (used in `permissions.yaml`) or `model_id`/`group_id` (used in forms) and populates the counterpart automatically.
- For how the ORM enforces these permissions at runtime (`check_access`, ownership rules, superuser bypass), see [`../orm/access-control.md`](../orm/access-control.md).

### 4. Instance Parameters & Section-Patched Settings UI
1. `_ensure_default_parameters(env)` in `alycante/modules/installation.py` inspects `CoreParameters._fields` defaults and creates row `#1` if `core.parameters` is empty.
2. In `views/menus.yaml`, the **Parameters** menu item (`core.menu` / `core.parameters`) links to `page: core.parameters` (`/core/parameters/:id`, resolved to record `1`).
3. `Parameters.tsx` declares `deferViewPatching: true` on `pageDefinition` and renders `<ModelFormPage page={page} stayOnPage afterSave={applyParameters}>` wrapping `<ViewPatchProvider activeSectionId={activeSectionId}>` and `<ViewPatchApplier>`.
4. Extension pages (starting with `ParametersGeneral.tsx`, `id: 'core.parameters.general'`, `inherit: 'core.parameters'`) export two `viewPatches` with a matching `sectionId`:
   - One patch targeting `//nav[contains(@class,'parameters-nav')]` (`position: 'inside'`) with `sectionId`, `label`, `sequence`, and optional `group` / `groupLabel` (which `Parameters.tsx` extracts via `sidebarSectionsFromPatches()` to build the left navigation sidebar).
   - One patch targeting `//div[contains(@class,'parameters-page__content')]` (`position: 'inside'`) with the same `sectionId`, rendering the section's `<ModelFormFields names={[...]} />` only when `activeSectionId === sectionId`.

## Invariants & Gotchas

- **`is_superuser` is `readonly=True`**: Regular form submissions and user profile updates cannot escalate `is_superuser`; it is only set via seed data (`users.yaml`) or backend `sudo()` calls.
- **`CoreModelAccess.create()` requires existing model and group**: When seeding `data/permissions.yaml`, referenced `model_name` and `group_name` records must already exist in `core.model` and `core.groups` (which `metadata_sync` and `groups.yaml` ensure during module installation).
- **Saving Parameters reloads the app**: `Parameters.tsx` passes `afterSave={applyParameters}` to `ModelFormPage`, which calls `reloadApp()` so changes to `application_name`, `default_language`, or `dark_mode` take effect across the entire frontend shell.

## How to Extend or Modify

- **Adding a new setting to `core.parameters` from another addon**:
  1. Create a model extension with `_inherit = "core.parameters"` adding your new fields.
  2. Create a TSX view with `pageDefinition = { id: '<addon>.parameters', inherit: 'core.parameters', fields: ['...'], sequence: 20 }` and export `viewPatches` targeting `//nav[contains(@class,'parameters-nav')]` and `//div[contains(@class,'parameters-page__content')]` with a unique `sectionId`.
  3. See [`../pages-and-views/INDEX.md`](../pages-and-views/INDEX.md) for full `viewPatches` syntax.
- **Adding default model permissions for an addon**:
  Create `alycante/addons/<slug>/data/permissions.yaml` with `model: core.model.access` records for `Administration` and `Internal` groups, and list `"data/permissions.yaml"` in `__manifest__.py["data"]`.
