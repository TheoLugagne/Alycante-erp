# Budget ORM Models

## Purpose & Scope

This guide documents the five `budget.*` ORM models (`budget.account`, `budget.envelope`, `budget.envelope.period`, `budget.transaction`, `budget.recurring.payment`), their stored vs non-stored computed amounts, transaction `create()` / `_on_write` hooks, the `@onchange("envelope_id")` handler on transactions, calendar helpers in `recurrence.py`, and catch-up services in `generation.py`. HTTP callers of catch-up are `BudgetDashboardView` and `BudgetGenerateView` in [`./api.md`](./api.md). There is no scheduler.

## Key Files & Symbols

- `alycante/addons/budget/models/__init__.py` — Re-exports `Account`, `Envelope`, `EnvelopePeriod`, `RecurringPayment`, `Transaction` (required: `load_addon()` imports this file only). Catch-up functions are not re-exported.
- `alycante/addons/budget/models/recurrence.py` — Pure (no ORM) calendar helpers: `period_bounds()`, `next_occurrence()`. No `dateutil`.
- `alycante/addons/budget/models/common.py` — Shared helpers: `period_bounds()` (thin ORM-tolerant facade over `recurrence.period_bounds`), `grouped_sum()`, `round_amount()`, `validate_kind_counterpart()`, `validate_amount()`.
- `alycante/addons/budget/models/generation.py` — ORM catch-up: `ensure_envelope_periods(env, until)`, `generate_due_payments(env, until, payment_ids=None)`. Import directly (`from alycante.addons.budget.models.generation import ...`). HTTP callers: `controllers/budget_api.py` (see [`./api.md`](./api.md)).
- `alycante/addons/budget/models/Account.py` — `budget.account`: `balance` and `savings_progress` (non-stored).
- `alycante/addons/budget/models/Envelope.py` — `budget.envelope`: `current_actual`, `current_remaining`, `current_percent` (non-stored, current period).
- `alycante/addons/budget/models/EnvelopePeriod.py` — `budget.envelope.period`: stored `name` (`Courses — 2026-11`), non-stored actuals, `get_or_create_for()`.
- `alycante/addons/budget/models/Transaction.py` — `budget.transaction`: stored `signed_amount`, period resolution, kind/counterpart validation, `@onchange("envelope_id")`.
- `alycante/addons/budget/models/RecurringPayment.py` — `budget.recurring.payment`: initializes `next_due_date` from `start_date` on create.
- `tests/test_budget_recurrence.py` — Pure (no ORM) tests of `period_bounds` / `next_occurrence` (monthly/quarterly/yearly windows, leap February, year rollover, month-end clamp without sticking, `interval` / `day_of_month`).
- `tests/test_budget_generation.py` — In-memory FakeEnv (`search` / `read` / `create` / `browse` + `UPDATE` cursor) for `ensure_envelope_periods` / `generate_due_payments`. Does not hit PostgreSQL.
- `tests/test_budget_amounts.py` — Real `_compute_*` methods with Recordset cache + in-memory `SumCursor` for `grouped_sum`: `signed_amount`, account `balance`, period `amount_actual`.

## Architecture & Data Flow

### Model Graph

Each arrow is a `Many2One` (FK owner). `One2Many` fields (`transaction_ids`, `period_ids`) are virtual inverses.

```text
budget.transaction.account_id            → budget.account
budget.transaction.counterpart_account_id → budget.account
budget.transaction.envelope_id           → budget.envelope
budget.transaction.envelope_period_id    → budget.envelope.period
budget.transaction.recurring_payment_id  → budget.recurring.payment
budget.envelope.period.envelope_id       → budget.envelope
budget.recurring.payment.account_id      → budget.account
budget.recurring.payment.envelope_id     → budget.envelope
```

### Computed Amounts

`@depends` does not recompute through a `One2Many`, so aggregates are `store=False` and evaluated on `read()` with a grouped `SUM` (`grouped_sum()`). Amounts are `fields.Float` rounded to 2 decimals in each compute.

| Model | Field | Storage | Formula |
|-------|-------|---------|---------|
| `budget.transaction` | `signed_amount` | `store=True` | `+amount` if `kind == "income"`, else `-amount` (expense and transfer) |
| `budget.account` | `balance` | non-stored | `initial_balance` + `SUM(signed_amount)` on `account_id` + `SUM(amount)` of transfers received on `counterpart_account_id` |
| `budget.account` | `savings_progress` | non-stored | `100 * balance / savings_goal`, or `0` when the goal is missing/zero |
| `budget.envelope` | `current_actual` / `current_remaining` / `current_percent` | non-stored | Actuals of the period covering today; remaining and percent use `amount_planned` |
| `budget.envelope.period` | `name` | `store=True` | `"{envelope.name} — {date_start:%Y-%m}"` |
| `budget.envelope.period` | `amount_actual` / `amount_remaining` / `consumption_percent` | non-stored | `SUM(amount)` of non-transfer transactions on this period |

### Transaction Create / Write

1. **`create()`** copies `vals`, then `_prepare_transaction_vals()`:
   - Rejects negative `amount`.
   - Requires `counterpart_account_id` **iff** `kind == "transfer"` (and forbids it otherwise; source ≠ counterpart).
   - Clears envelope fields on transfers (transfers never feed an envelope).
   - Resolves `envelope_period_id` from `(envelope_id, date)` via `EnvelopePeriod.get_or_create_for()`, creating the missing period and freezing `amount_planned`.
2. **`_check_write()`** re-validates amount and kind/counterpart **before** the SQL `UPDATE`.
3. **`_on_write()`** (after commit) re-resolves `envelope_period_id` when `kind`, `envelope_id`, or `date` change. `envelope_period_id` is `readonly=True`, so the hook writes it with a parameterized `UPDATE` (same pattern as `project.task` `completion_percent`).
4. **`@onchange("envelope_id")`** sets `kind` from `envelope.kind` on the draft form recordset (cache only; no SQL).

`period_bounds(day, periodicity)` in `recurrence.py` returns inclusive `(date_start, date_end)` for `monthly` / `quarterly` / `yearly` (unknown or `None` → monthly). Windows are calendar-aligned, not envelope-`start_date`-aligned. `common.period_bounds()` coerces `as_date(day) or date.today()` then delegates; `EnvelopePeriod` still imports the facade. `get_or_create_for()` is idempotent on `(envelope_id, date_start)`.

### Recurring Payments

`create()` applies the same kind/counterpart rules, clears `envelope_id` on transfers, and sets readonly `next_due_date` from `start_date` when omitted. Occurrence stepping is `next_occurrence()` in `recurrence.py`; materialization is `generate_due_payments()` in `generation.py` (no scheduler). HTTP callers import the service from this module: dashboard and generate in [`./api.md`](./api.md).

`next_occurrence(day, frequency, interval=1, day_of_month=None)` returns the first occurrence strictly after *day*. `interval` is clamped to ≥ 1. Weekly adds `interval` weeks and ignores `day_of_month`. Monthly / quarterly / yearly add `interval` / `3 * interval` / `12 * interval` months then clamp. `day_of_month` is the stable unclamped anchor: 31 January + 1 month → 28/29 February, and the next month returns to the 31st (does not stick at 28). Yearly 29 February clamps to 28 February on non-leap years and returns to the 29th on the next leap year. Unknown `frequency` raises `ValueError`.

### Catch-up Services

`ensure_envelope_periods(env, until) -> int` walks each active envelope from `start_date` through `min(until, end_date)` by `period_bounds` windows (`date_end + 1 day`). It reuses `EnvelopePeriod.get_or_create_for()`, so `amount_planned` is frozen on create and `(envelope_id, date_start)` stays idempotent. The calendar window that overlaps `start_date` is created even when `date_start < envelope.start_date`. Existing periods are not rewritten. Returns the count of newly created periods.

`generate_due_payments(env, until, payment_ids=None) -> int` materializes `budget.transaction` rows from `next_due_date` (or `start_date`) through *until*. Domain is always `active=True`; when `payment_ids` is `None` it also requires `auto_generate=True`; when ids are given, those active payments are generated and `auto_generate` is ignored. Existing `(recurring_payment_id, date)` rows are skipped but the cursor still advances. After the walk it persists readonly `next_due_date` / `last_generated_date` via parameterized `UPDATE` + `_cache_update` + commit (`Recordset.write` skips readonly). `Transaction.create()` still resolves `envelope_period_id`. The day-of-month anchor is `payment.day_of_month` or `start_date.day`. Returns the newly created transaction count.

The dashboard and generate controller call `ensure_envelope_periods` then `generate_due_payments` (see [`./api.md`](./api.md)). Do not add a second catch-up path in the controller.

## Invariants & Gotchas

- **Non-stored aggregates are not searchable or sortable** in list domains. List `search` maps omit them (`balance`, `savings_progress`, envelope `current_*`, period actuals); they are displayed only. Volume-driven persistence (`store=True` plus `_on_create` / `_on_write` / `_on_unlink` on `budget.transaction`) is deferred.
- **`envelope_period_id` cannot be written through `Recordset.write()`** (`readonly=True` is skipped in `_prepare_values` when `create=False`). Create-time assignment works; later corrections go through `_store_period_columns()`.
- **Do not assign `envelope_period_id` inside `@onchange`.** It is readonly and not computed, so a draft assignment raises `AlycanteError`.
- **Transfers debit `account_id` and credit `counterpart_account_id` in one row.** Incoming transfer amounts are added in `balance` via the counterpart grouped query, not via `Account.transaction_ids` (that One2Many only inverts `account_id`).
- **`next_due_date` / `last_generated_date` are readonly.** Catch-up must not use `Recordset.write()` for them (same parameterized-`UPDATE` pattern as `envelope_period_id`).
- **Catch-up is idempotent.** Re-running `ensure_envelope_periods` / `generate_due_payments` does not duplicate periods or transactions and does not rewrite frozen `amount_planned`.
- **Loops are capped** (`_MAX_PERIOD_STEPS = 240`, `_MAX_OCCURRENCE_STEPS = 1000`) so a bad cursor cannot walk forever.

## How to Extend or Modify

- **Change how a period is bounded**: edit `period_bounds()` in `models/recurrence.py` (not `common.py`). Callers: `common.period_bounds()` (facade used by `EnvelopePeriod.get_or_create_for()`) and `ensure_envelope_periods()`. Extend `tests/test_budget_recurrence.py`.
- **Change occurrence stepping**: edit `next_occurrence()` in `models/recurrence.py`. Keep `day_of_month` as the unclamped anchor so month-end dates do not stick after clamping. Extend `tests/test_budget_recurrence.py`.
- **Change catch-up policy**: edit `ensure_envelope_periods()` / `generate_due_payments()` in `models/generation.py`. Do not add those names to `models/__init__.py` (that file re-exports Model classes only). HTTP callers stay in `controllers/budget_api.py` (`_catch_up`). Extend `tests/test_budget_generation.py` (FakeEnv; do not add a PostgreSQL fixture).
- **Change account balance or other amount computes**: edit `_compute_balance` on `budget.account` (keep the counterpart-transfer term or savings transfers will not credit the destination), `_compute_signed_amount` on `budget.transaction`, or `_compute_amount_actual` on `budget.envelope.period`. Extend `tests/test_budget_amounts.py` (Recordset cache + `SumCursor` for `grouped_sum`).
- **After model changes on an installed addon**: `python cli/modules -u budget`.
