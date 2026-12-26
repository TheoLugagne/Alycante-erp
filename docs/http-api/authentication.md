# Authentication, Sessions & Password Handling

## Purpose & Scope

Alycante uses Django session cookies storing the authenticated `core.users` record ID under `request.session["alycante_uid"]`. This guide covers the session helper functions in `alycante/http/auth.py`, the DRF permission base views in `alycante/http/views.py`, the auth controller endpoints in `alycante/addons/core/controllers/auth.py`, credential verification in `CoreUsers.authenticate`, and password hashing/legacy upgrades in `alycante/tools/password.py`.

## Key Files & Symbols

- `alycante/http/auth.py` — `SESSION_USER_KEY` (`"alycante_uid"`), `get_request_uid()`, `login_user()`, `logout_user()`, `env_for_uid()`, `get_authenticated_env()`.
- `alycante/http/views.py` — `PublicAPIView`, `AuthenticatedAPIView`, `SuperuserAPIView`.
- `alycante/addons/core/controllers/auth.py` — `MIN_PASSWORD_LENGTH` (`8`), `PROFILE_FIELDS`, `_user_profile()`, `AuthRegisterView`, `AuthLoginView`, `AuthLogoutView`, `AuthMeView`.
- `alycante/addons/core/models/users.py` — `CoreUsers`, `CoreUsers.authenticate()`, `CoreUsers.check_password()`, `CoreUsers._get_stored_password()`, `CoreUsers._upgrade_legacy_password()`.
- `alycante/tools/password.py` — `hash_password()`, `verify_password()`.
- `api/alycante.py` — `get_env()`: Binds the current request's session UID to the base ORM `Environment`.

## Architecture & Data Flow

### 1. Session Management & Environment Scoping

1. **Session Storage (`alycante/http/auth.py`)**:
   - `login_user(request, user_id)` sets `request.session["alycante_uid"] = int(user_id)` and marks `request.session.modified = True`.
   - `logout_user(request)` pops `"alycante_uid"` from `request.session`.
   - `get_request_uid(request)` reads `"alycante_uid"`, converts it to `int`, and returns `uid` if `uid > 0` else `None`.
2. **ORM Environment Scoping (`api/alycante.py` & `alycante/http/auth.py`)**:
   - During a request, `AlycanteTransactionMiddleware` stores the active `HttpRequest` in `request_context`.
   - When any controller or view calls `get_env()`, `api.alycante.get_env()` retrieves the singleton base environment (`uid=1` by default) and calls `env_for_uid(base, get_request_uid(request))`.
   - If a session user is logged in (`uid is not None`), `base.with_user(uid)` returns a shallow copy of the `Environment` bound to that user ID. All subsequent ORM calls in the view enforce `core.model.access` and record ownership rules for `uid`.

### 2. Base DRF View Classes (`alycante/http/views.py`)

All Alycante DRF views inherit from one of three base classes:

1. **`PublicAPIView`**: Sets `authentication_classes = []` and `permission_classes = []` (bypasses DRF's built-in `SessionAuthentication` CSRF enforcement and allows unauthenticated callers).
2. **`AuthenticatedAPIView(PublicAPIView)`**: Overrides `dispatch()` to run `_authentication_error(request)` before invoking the HTTP method handler:
   - Reads `uid = get_request_uid(request)`. If `None`, returns `401 Unauthorized` (`{"error": "Authentication required."}`).
   - Uses `get_env().sudo()["core.users"].browse(uid).exists()` to verify the user row exists and `is_active is True`. If missing or inactive, returns `401 Unauthorized`.
3. **`SuperuserAPIView(AuthenticatedAPIView)`**: Calls `super()._authentication_error(request)` first, then checks `is_superuser is True` on the `core.users` record. If false, returns `403 Forbidden` (`{"error": "Superuser access required."}`).

### 3. Auth Controller Endpoints (`alycante/addons/core/controllers/auth.py`)

All auth endpoints return a sanitized user profile built by `_user_profile(user)`, which reads `PROFILE_FIELDS = ("name", "email", "is_active", "is_superuser", "groups")` and converts `groups` into a flat list of integer IDs under `group_ids` (never exposing `password`).

| Endpoint | View | Base Class | Behavior |
|----------|------|------------|----------|
| `POST /api/auth/register/` | `AuthRegisterView` | `PublicAPIView` | Returns `403 Forbidden` unless `core.parameters.allow_registration` is enabled (off by default). Validates `name`, `email`, and `password` (`len >= 8`). Checks uniqueness on `email` via `env.sudo()["core.users"]`. Creates user with `is_active=True, is_superuser=False`, assigns the `"Internal"` group (`core.groups`) if present, calls `login_user(request, user.id)`, and returns `201 Created` with `_user_profile(user)`. |
| `POST /api/auth/login/` | `AuthLoginView` | `PublicAPIView` | Validates non-empty `email` and `password`. Calls `CoreUsers.authenticate(env, email, password)`. Returns `401` on failure; on success calls `login_user(request, user.id)` and returns `200 OK` with `_user_profile(user)`. |
| `POST /api/auth/logout/` | `AuthLogoutView` | `PublicAPIView` | Calls `logout_user(request)` and returns `{"status": "ok"}`. |
| `GET / PATCH /api/auth/me/` | `AuthMeView` | `AuthenticatedAPIView` | `GET` returns `_user_profile(user)`. `PATCH` validates optional `name`, `email`, and `password` (ignoring empty/null `password`, enforcing `len >= 8` when non-empty), writes via `env.sudo()`, and returns updated `_user_profile(user)`. |

### 4. Password Hashing & Legacy Upgrade

Password fields (`fields.Char(password=True)`) are stripped when read through standard ORM `.read()` calls.

- **Hashing (`alycante/tools/password.py`)**:
  - `hash_password(plain)`: Calls Django's `identify_hasher(plain)`. If `plain` is already a valid Django hash string, returns `plain` unchanged (preventing double-hashing); otherwise hashes it with `make_password(plain)`. The ORM automatically applies `hash_password` when writing to a `password=True` field.
  - `verify_password(plain, stored)`: Calls `identify_hasher(stored)`. If `stored` is a valid Django hash, verifies via `check_password(plain, stored)`. If `identify_hasher` raises `ValueError` (e.g. a legacy plain-text password from YAML seed data), falls back to constant equality `plain == stored`.
- **Authentication & Automatic Hash Upgrade (`CoreUsers.authenticate` in `alycante/addons/core/models/users.py`)**:
  1. Searches `env.sudo()["core.users"]` by `email`.
  2. Verifies `is_active is True`.
  3. Fetches the raw `password` column directly from PostgreSQL via `_get_stored_password()` (since ORM `.read()` redacts `password=True` fields).
  4. Calls `verify_password(password, stored)`.
  5. If valid, calls `user._upgrade_legacy_password(password, stored)`: if `identify_hasher(stored)` raises `ValueError`, it executes `self.write({"password": plain})` to transparently upgrade the plain-text seed password to a Django hash in the database.

## Invariants & Gotchas

- **`password=True` fields cannot be read via `Recordset.read()`**: `user.read(["password"])` does not return the stored hash. Always use `user._get_stored_password()` or `user.check_password(plain)` on `core.users`.
- **Unauthenticated `get_env()` defaults to base environment (`uid=1`)**: When no session user is logged in (`get_request_uid(request)` is `None`), `env_for_uid(base, None)` returns `base` (whose default `uid` is `1`). Views that require a logged-in user **must** inherit from `AuthenticatedAPIView` (or explicitly check `get_request_uid(request)` as `PageListView` does) rather than assuming `get_env().uid` is an authenticated session user.
- **New registered users receive the `"Internal"` group**: `AuthRegisterView.post()` looks up `core.groups` with `name = "Internal"` and assigns it to the new user so standard internal ACL rules apply immediately.

## How to Extend or Modify

- **Adding fields to the `/api/auth/me/` profile response**:
  1. Add the field name to `PROFILE_FIELDS` in `alycante/addons/core/controllers/auth.py`.
  2. If the field is editable by the user on their own profile, validate and copy it in `_validate_profile_patch()`.
- **Restricting an endpoint to superusers**:
  - Subclass `SuperuserAPIView` from `alycante.http.views` instead of `AuthenticatedAPIView`.
- **See also**: [`./controllers.md`](./controllers.md), [`./generic-views-and-endpoints.md`](./generic-views-and-endpoints.md), and [`../addon-core/INDEX.md`](../addon-core/INDEX.md).
