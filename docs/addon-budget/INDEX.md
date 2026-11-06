# Budget Addon — Documentation Index

## Overview

The `budget` addon (`alycante/addons/budget/`) is a standalone household-budget module (`depends: ["core"]`). It registers five ORM models (`budget.account`, `budget.envelope`, `budget.envelope.period`, `budget.transaction`, `budget.recurring.payment`), calendar helpers (`models/recurrence.py`), catch-up services (`models/generation.py`), and two authenticated HTTP routes in `controllers/budget_api.py`: `GET /api/budget/dashboard/` (`budget.api.dashboard`) and `POST /api/budget/generate/` (`budget.api.generate`). Generic list/form TSX views declare `model` and default-export `ModelListPage` / `ModelFormPage` (Auto-CRUD bound). Dashboard (`BudgetDashboard.tsx`, `/budget`) and QuickEntry (`QuickEntry.tsx`, `/budget/quick`) are custom React pages (`type: 'list'`, no `model`, so they do not bind Auto-CRUD). Shared list widgets live in `views/budgetUi.tsx` (`budget_signed`, `budget_progress`, registered via `registerFieldWidget`). It also ships a Budget sidebar, `styles/budget.css`, `budget` i18n keys, and `data/permissions.yaml` (`Administration` full CRUD on all five models; `Internal` full CRUD on `budget.transaction`, read-only on the other four). Envelope-period pages stay out of the sidebar. There is no scheduler.

Primary codebase location:
- `alycante/addons/budget/` — Manifest, ORM models (`models/`), HTTP controller (`controllers/budget_api.py`, no `controllers/__init__.py`), React pages (`views/`), shared widgets (`views/budgetUi.tsx`, not in `pages[]`), `views/menus.yaml`, `styles/budget.css`, and `data/permissions.yaml`.
- `frontend/src/core/fields/registry.ts` — `registerFieldWidget` used by `budgetUi.tsx` (`budget_signed`, `budget_progress`).
- `frontend/src/i18n/locales/{en,fr}/common.json` — `budget` namespace for dashboard, quick-entry, and kind strings.
- `tests/test_budget_recurrence.py` — Pure (no ORM) tests of `period_bounds` / `next_occurrence`.
- `tests/test_budget_generation.py` — In-memory FakeEnv tests of `ensure_envelope_periods` / `generate_due_payments` (no PostgreSQL).
- `tests/test_budget_amounts.py` — Recordset cache + in-memory `grouped_sum` cursor for `signed_amount`, account `balance`, and period `amount_actual`.
- `tests/test_budget_api.py` — HTTP tests for `GET /api/budget/dashboard/` and `POST /api/budget/generate/` (mock env, patched catch-up).
- `frontend/tests/budget/budgetUi.test.tsx` — jsdom tests for the custom dashboard and quick-entry pages (hero, over-budget, overdue, retry, transfer chip, empty accounts).
- `frontend/tests/core/fields/FieldValue.test.tsx` — `SelectionField` `data-selection` and `budget_signed` after the budget widget module loads.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./budget-addon.md`](./budget-addon.md) | Addon layout, manifest keys, `budgetUi.tsx` widgets (`budget_signed`, `budget_progress`), generic CRUD page ids/paths/`model` (still `ModelListPage`), custom dashboard/quick-entry layout (`type: 'list'`, no `model`), `styles/budget.css`, menu tree, Auto-CRUD prefixes, `data/permissions.yaml` (`Administration` / `Internal`), and how to install/sync | Changing list/form `fields`/`search`/`tabs`/named widgets, editing dashboard/quick-entry UI, changing model ACLs, or debugging Auto-CRUD binding |
| [`./models.md`](./models.md) | Five `budget.*` models, stored `signed_amount`, non-stored aggregates, transaction create/`_on_write` period resolution, `@onchange("envelope_id")`, `period_bounds` / `next_occurrence`, and catch-up (`ensure_envelope_periods`, `generate_due_payments`) | Adding or changing budget fields, computes, validation, recurrence math, or envelope/payment catch-up |
| [`./api.md`](./api.md) | `BudgetMixin._handle`, dashboard payload (`accounts`, `savings`, `envelopes`, `upcoming`, `totals`), and generate body (`until`, `payment_ids`) | Changing `/api/budget/dashboard/` or `/api/budget/generate/`, catch-up HTTP wiring, or adding budget `@route` endpoints |
