# Budget HTTP API

## Purpose & Scope

`alycante/addons/budget/controllers/budget_api.py` exposes two authenticated `@route` endpoints: a dashboard read (`GET /api/budget/dashboard/`) and an explicit catch-up command (`POST /api/budget/generate/`). These routes are **not** Auto-CRUD. Generic list/form pages declare `model` and bind `/api/budget/accounts/` and sibling prefixes (see [`./budget-addon.md`](./budget-addon.md)). Catch-up functions are imported from `models/generation.py` and are not re-exported from `models/__init__.py`. There is no scheduler.

## Key Files & Symbols

- `alycante/addons/budget/controllers/budget_api.py` — `BudgetMixin`, `BudgetDashboardView` (`GET /api/budget/dashboard/`, name `budget.api.dashboard`), `BudgetGenerateView` (`POST /api/budget/generate/`, name `budget.api.generate`). No `controllers/__init__.py`.
- `alycante/addons/budget/models/generation.py` — `ensure_envelope_periods(env, until)`, `generate_due_payments(env, until, payment_ids=None)`. Import these from this module, not from `models/__init__.py`.
- `tests/test_budget_api.py` — Mock `Environment`, patch catch-up on the controller module, `APIRequestFactory` + session.

## Architecture & Data Flow

### 1. Loader, Auth & Errors

`load_addon()` imports every `controllers/*.py` with `all_modules=True`. Do **not** add `controllers/__init__.py`: that file would import the same modules again and double-register `@route`.

Both views inherit `(AuthenticatedAPIView, BudgetMixin)` and wrap work in `self._handle(handler)`. `_handle` catches `(ValidationError, MissingError, AccessError, AlycanteError)` and returns `orm_error_response(exc)`.

### 2. Catch-up Order

`_catch_up(env, until, payment_ids=None)` always calls `ensure_envelope_periods(env, until)` **then** `generate_due_payments(env, until, payment_ids)`. Dashboard passes `until=date.today()` and `payment_ids=None` (active + `auto_generate`). Generate forwards the parsed body.

### 3. Endpoint Reference

| Route Name | Method & URL | Request | Response |
|---|---|---|---|
| `budget.api.dashboard` | `GET /api/budget/dashboard/` | Query params ignored. `until` is always `date.today()`. | `{ accounts, savings, envelopes, upcoming, totals }` for the current period (HTTP 200). |
| `budget.api.generate` | `POST /api/budget/generate/` | `{ "until"?: "YYYY-MM-DD", "payment_ids"?: [...] }`. Non-dict body treated as `{}`. Extra keys ignored. | `{ "created": <new transactions>, "periods": <new envelope periods> }` (HTTP 200, not 201). |

### 4. Dashboard Payload

After catch-up, the handler searches active rows and serializes them. Envelope `current_*` fields already cover today, so the controller does **not** query `budget.envelope.period`. ORM dates are `datetime.date`; the controller emits ISO `YYYY-MM-DD` strings (or `null`). Amounts are `round_amount` (2 decimals; missing numeric values → `0.0`).

**`accounts`**: active `budget.account` ordered `name, id`. Fields: `id`, `name`, `account_type`, `bank_name`, `color`, `balance`, `savings_goal`, `savings_progress`.

**`savings`**: subset of those serialized accounts where `account_type` is in `{savings, investment}` **or** `savings_goal > 0`. Same shape. The same account can appear in both `accounts` and `savings`.

**`envelopes`**: active `budget.envelope` ordered `name, id`. Fields: `id`, `name`, `kind`, `periodicity`, `color`, `amount_planned`, `current_actual`, `current_remaining`, `current_percent`.

**`upcoming`**: active `budget.recurring.payment` ordered `next_due_date, id`, `limit=10`. `search()` does not apply model `_order`, so the controller must pass `order`. Includes overdue rows and `auto_generate=False`. Fields: `id`, `name`, `kind`, `amount`, `account_id`, `envelope_id`, `frequency`, `next_due_date` (ISO string or `null`), `auto_generate`.

**`totals`** (all rounded):

| Key | Source |
|-----|--------|
| `balance` | Sum of **all** account balances |
| `savings` / `savings_goal` | Sum of the **savings subset** only (not added on top of `balance`) |
| `income_planned` / `income_actual` | Envelopes with `kind=income` (`amount_planned` / `current_actual`) |
| `expense_planned` / `expense_actual` | Envelopes with `kind=expense` |
| `remaining` | `expense_planned - expense_actual` |

### 5. Generate Body

- **`until`**: missing / `null` / `""` → today. Invalid values (bad ISO, non-date like `123`) → HTTP 400 `{"error": "Invalid until date."}`.
- **`payment_ids`**: missing / `null` → `None` (auto-generate payments). Must be a list, else HTTP 400 `{"error": "payment_ids must be a list."}`. Empty list is passed through (`generate_due_payments` returns 0; periods are still ensured). Invalid ids → HTTP 400 `{"error": "Invalid payment_ids."}`.

## Invariants & Gotchas

- **Custom `@route` vs Auto-CRUD.** Dashboard and generate stay in this controller. List/form CRUD is bound from TSX `model` pages: `/api/budget/accounts/`, `/api/budget/envelopes/`, `/api/budget/envelope.periods/`, `/api/budget/transactions/`, `/api/budget/recurring.payments/` (see [`./budget-addon.md`](./budget-addon.md)).
- **No `controllers/__init__.py`.** Loader `all_modules=True` already imports `budget_api.py`.
- **Do not re-export catch-up from `models/__init__.py`.** Import `ensure_envelope_periods` / `generate_due_payments` from `models.generation` (the controller already does).
- **Dashboard ignores query `until`.** Only `POST /api/budget/generate/` accepts an `until` date.
- **`search()` needs an explicit `order`.** Upcoming uses `order="next_due_date, id"` plus `limit=10`.
- **Generate is HTTP 200.** It is a command, not a resource create (`201`).
- **Session plus model ACL.** These views require a logged-in session (`AuthenticatedAPIView`). Catch-up and dashboard reads then go through ORM `search`/`create` on `budget.*`, so they also need the `core.model.access` rows in [`./budget-addon.md`](./budget-addon.md) (`data/permissions.yaml`). `Internal` has `perm_read` on accounts/envelopes/periods/payments and full CRUD on transactions; creating a missing `budget.envelope.period` during catch-up still requires `perm_create` on that model.

## How to Extend or Modify

- **Change dashboard fields or totals**: edit serializers / `_dashboard_payload` / `_totals` in `controllers/budget_api.py`. Do not reimplement model CRUD in this controller; list/form Auto-CRUD is bound from the TSX pages (see [`./budget-addon.md`](./budget-addon.md)).
- **Change catch-up policy**: edit `models/generation.py`. Keep the dashboard/generate call order (periods, then payments).
- **Add another budget `@route`**: new class in `controllers/budget_api.py` inheriting `(AuthenticatedAPIView, BudgetMixin)`, wrap the body in `self._handle(handler)`, and omit `controllers/__init__.py`.
- **Tests**: extend `tests/test_budget_api.py` for these HTTP routes (mock `env`, patch `ensure_envelope_periods` and `generate_due_payments` on `alycante.addons.budget.controllers.budget_api`, `APIRequestFactory` + session). Calendar helpers, catch-up, and amount computes are covered in `tests/test_budget_recurrence.py`, `tests/test_budget_generation.py`, and `tests/test_budget_amounts.py` (see [`./models.md`](./models.md)).
