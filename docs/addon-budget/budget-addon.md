# Budget Addon Layout

## Purpose & Scope

`alycante/addons/budget/` is the household-budget addon (`depends: ["core"]`). This guide documents the installable layout: `__manifest__.py`, generic `ModelListPage` / `ModelFormPage` CRUD views, custom dashboard and quick-entry React pages (`type: 'list'`, no `model`), shared list widgets in `views/budgetUi.tsx`, sidebar menus, stylesheet, `data/permissions.yaml` (`core.model.access` for `Administration` and `Internal`), and the HTTP controller. ORM models are documented in [`./models.md`](./models.md). Dashboard and generate endpoints are documented in [`./api.md`](./api.md). API, models, permissions, and `menus.yaml` are unchanged by the dashboard/quick-entry visual pass.

## Key Files & Symbols

- `alycante/addons/budget/__manifest__.py` — `manifest`: `name: "Budget"`, `version: "1.0.0"`, `depends: ["core"]`, `pages` (12 TSX files: 10 generic CRUD + 2 custom pages), `menus: "views/menus.yaml"`, `styles: ["styles/budget.css"]`, `data: ["data/permissions.yaml"]`. `views/budgetUi.tsx` is **not** a page (no `pageDefinition`, not in `pages[]`).
- `alycante/addons/budget/__init__.py` — Package docstring only.
- `alycante/addons/budget/controllers/budget_api.py` — `BudgetDashboardView` (`GET /api/budget/dashboard/`) and `BudgetGenerateView` (`POST /api/budget/generate/`). No `controllers/__init__.py` (see [`./api.md`](./api.md)).
- `alycante/addons/budget/models/__init__.py` — Re-exports the five `budget.*` model classes. Because this file exists, `load_addon()` imports it alone and does not auto-import sibling `models/*.py` files.
- `alycante/addons/budget/views/budgetUi.tsx` — Shared dashboard/quick-entry/list UI. Exports `formatMoney` (`Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' })`), `clampPercent`, `cssVars`, `swatchStyle`, `resolveTransactionKind()`, `BudgetKindChip`, `BudgetProgressBar`, `SignedAmountField` (widget `budget_signed`), `BudgetProgressField` (widget `budget_progress`), and `registerBudgetWidgets()`. Module load calls `registerBudgetWidgets()`, which is idempotent and registers both widgets via `registerFieldWidget` (see [`../frontend/fields-and-relational-widgets.md`](../frontend/fields-and-relational-widgets.md)). List pages side-effect-import `./budgetUi` so the widgets exist in the lazy chunk that renders those lists.
- `alycante/addons/budget/views/*.tsx` — Ten list/form pages export `pageDefinition` with `model`, `fields`, and `search` / `tabs` as needed, and default-export `ModelListPage` or `ModelFormPage`. `BudgetDashboard.tsx` (`budget.dashboard`, `/budget`) and `QuickEntry.tsx` (`budget.quick`, `/budget/quick`) are custom React pages (`type: 'list'`, no `model`).
- `alycante/addons/budget/views/menus.yaml` — Root `budget.menu` (`sequence: 25`) and six children (dashboard, quick entry, transactions, envelopes, recurring payments, accounts). Envelope-period pages exist but are not in the sidebar (intentional).
- `alycante/addons/budget/styles/budget.css` — BEM prefix `budget-`. Covers `.budget-page` (`.budget-page--dashboard`, `.budget-page--quick` with `overflow-y: auto`), hero/main/upcoming dashboard layout, chips, skeleton, error banner, progress cells, account cards, savings gauge, envelopes (`.budget-envelope--over`), upcoming (never `display: none`), empty states, and quick-entry two-column pad/side (`.budget-quick__pad`, `.budget-quick__side`, `.budget-quick__amount`, `.budget-quick__recent`, `.budget-quick__recent-main`). Kind chips share `.budget-chip--expense|income|transfer` and `.field-selection--expense|income|transfer`. Tokens include `var(--color-surface)` and `var(--radius-lg)`. Already listed in `manifest["styles"]`.
- `alycante/addons/budget/data/permissions.yaml` — Seeded `core.model.access` records (`noupdate: true`, `yaml_ref` prefix `core.model.access_`). `Administration` has full CRUD on all five `budget.*` models. `Internal` has full CRUD on `budget.transaction` (daily entry) and read-only (`perm_read: true`, write/create/unlink `false`) on `budget.account`, `budget.envelope`, `budget.envelope.period`, and `budget.recurring.payment`.
- `alycante/addons/budget/i18n/fr.po` — French gettext catalog for field labels, selection labels (`Expense` / `Income` / `Transfer`, account types, frequencies), and validation messages. The same entries are merged into `locale/fr/LC_MESSAGES/django.po`. Page titles and `menus.yaml` names that are already French stay as written. Restart Django after `make i18n-compile`.
- `frontend/src/i18n/locales/en/common.json` and `frontend/src/i18n/locales/fr/common.json` — `budget` namespace (`dashboard`, `quick`, `kind`, `frequency`, `accountType`). Dashboard keys include `leftToSpend`, `onPlanned`, `accountsBalance`, `monthFlow`, `reached`, `over`, `retry`, `activeCount`, `upcomingCount`. Quick keys include `submitExpense`, `submitIncome`, `remove`, `subtitle`, `recentLimit`. Kind includes `transfer`. FR uses Recette / Virement / À venir.
- `frontend/tests/budget/budgetUi.test.tsx` — jsdom tests for dashboard load/generate/retry, hero remaining, over-budget (Sorties, not Cadeaux), overdue upcoming, empty copy with no `/new` CTAs, quick-entry create/unlink, transfer chip, no-accounts admin copy, keypad `tabIndex={-1}`, and Retirer/Remove.
- `frontend/tests/core/fields/FieldValue.test.tsx` — `data-selection` on `SelectionField` list values, and `budget_signed` after `import('@addons/budget/budgetUi')`.

## Architecture & Data Flow

### 1. Manifest & Discovery

`sync_available_modules()` reads `name` and `version` from `__manifest__.py` and upserts `core.module` with slug `budget`. `discover_addons(["budget"])` expands `depends: ["core"]` and loads `core` first. Installing the module (`python cli/modules -i budget`) then:

1. Imports `models/__init__.py` (registers `budget.*` classes and creates/syncs their tables).
2. Parses the 12 TSX `pageDefinition` objects and `views/menus.yaml`.
3. Registers `styles/budget.css` in `style_registry`.
4. Loads `data/permissions.yaml` (`noupdate: true` `core.model.access` rows; `CoreModelAccess.create()` resolves `model_name` / `group_name` after `sync_models_and_fields`).

`load_addon()` also imports `controllers/budget_api.py`. There is **no** `controllers/__init__.py`: the loader already imports every `controllers/*.py` (`all_modules=True`), and an `__init__.py` would double-register `@route`. See [`./api.md`](./api.md) for `GET /api/budget/dashboard/` and `POST /api/budget/generate/`.

### 2. Shared widgets (`budgetUi.tsx`)

`registerBudgetWidgets()` writes `budget_signed` → `SignedAmountField` and `budget_progress` → `BudgetProgressField` into the core `WIDGET_COMPONENTS` map. `resolveFieldComponent` consults that map **before** relational widget-prefix matching and type fallback, so a list field `{ name: 'signed_amount', widget: 'budget_signed' }` renders the budget widget even though the ORM type is `float`.

- **`SignedAmountField`**: in `edit` mode delegates to `FloatField`. List/detail: empty → `field-empty` em dash; non-numeric → `field-float`; otherwise `budget-amount--income` (positive, with a `+` prefix) or `budget-amount--expense`, formatted with `formatMoney`.
- **`BudgetProgressField`**: same edit/empty/NaN fallbacks; otherwise a `BudgetProgressBar` plus a rounded percent label (`.budget-progress-cell`).
- **`BudgetProgressBar`**: fill width is `clampPercent(percent)` (0–100). `percent > 100` adds `budget-bar__fill--over`. Optional `kind` adds `--income` / `--expense`. Optional `color` sets `--swatch`.
- **`BudgetKindChip`**: accepts `expense` / `income` / `transfer` (anything else falls back to `expense`) and translates `budget.kind.${kind}`.
- **`resolveTransactionKind(row)`**: returns `'transfer'` when `row.kind === 'transfer'` **or** `parseRelationalRef(row.counterpart_account_id)` is truthy; else `'income'` when `kind === 'income'`; else `'expense'`.

List pages import `./budgetUi` for the side-effect registration (Vite lazy-loads addon views per page). `budgetUi.tsx` itself is not listed in `manifest["pages"]`.

### 3. Custom pages (no `model`)

Custom pages use `type: 'list'` without `model` (the framework has no `'custom'` page type). Omitting `model` keeps them unbound from Auto-CRUD:

| File | `pageDefinition.id` | Path |
|------|---------------------|------|
| `BudgetDashboard.tsx` | `budget.dashboard` | `/budget` |
| `QuickEntry.tsx` | `budget.quick` | `/budget/quick` |

**Dashboard.** `BudgetDashboard` loads `GET /api/budget/dashboard/` via `dedupedFetchJson`. Layout:

1. **Header** — page name, month subtitle (`Intl.DateTimeFormat` with `month: 'long', year: 'numeric'` using `i18n.language`), and generate button (disabled while `generating` or `status !== 'ready'`).
2. **Loading** — `.budget-skeleton` (three hero blocks plus a wide block), `aria-busy="true"`.
3. **Error** — `.budget-banner.budget-banner--error` with the API message and a Réessayer / Try again button (`budget.dashboard.retry`) that calls `loadDashboard()`. Generate failures that happen after a successful load keep the existing payload and show a `page-status--error` line (no full-page error banner).
4. **Hero** (`.budget-dashboard__hero`, three cards) — Reste à dépenser (`totals.remaining`, meta `budget.dashboard.onPlanned` with `expense_planned`); Solde des comptes (`totals.balance`, account names joined with ` · `); Flux du mois (`income_actual` / `income_planned` and `expense_actual` / `expense_planned` with `BudgetKindChip` + `BudgetProgressBar`, percent `0` when planned is not `> 0`).
5. **Main grid** (`.budget-dashboard__main`) — envelopes on the left (`budget.dashboard.activeCount` when any exist); accounts then épargne in the right aside (circular `.budget-gauge` plus per-account bars). Envelope rows link to `/budget/envelopes/:id`. Account rows link to `/budget/accounts/:id`.
6. **Upcoming** (`.budget-dashboard__upcoming`) — **always rendered**. Empty copy is `budget.dashboard.noUpcoming`; the section is never `display: none`. Rows link to `/budget/recurring-payments/:id`. Integer `account_id` / `envelope_id` look up display names from the same payload's `accounts` / `envelopes` lists.

Envelope status (`envelopeStatus`):

- **Over-budget** when `current_percent > 100` → class `budget-envelope--over` and label `budget.dashboard.over`.
- **Reached** when `amount_planned > 0` and (`current_percent >= 100` or `current_remaining <= 0`) → `budget.dashboard.reached`.
- Otherwise remaining amount plus `budget.dashboard.remaining`.

Upcoming **overdue** when `next_due_date` is set and `next_due_date < today` (ISO `YYYY-MM-DD`) → `budget-upcoming__row--overdue` and chip `budget.dashboard.overdue` (FR En retard). Auto/manual chips stay on every row.

The generate button `POST`s `{}` to `/api/budget/generate/` (empty body is valid; default `until` is today), then refetches the dashboard with `{ silent: true }` (no skeleton). Amounts use `formatMoney` from `budgetUi.tsx`. Empty-state copy (`noAccounts`, `noSavings`, `noEnvelopes`, `noUpcoming`) has **no** `/new` CTAs. Payload shape is documented in [`./api.md`](./api.md).

**Quick entry.** Two-column form (`.budget-quick__form`): pad on the left, side on the right.

- **Pad** (`.budget-quick__pad`) — amount field, Dépense / Recette toggle (`budget.quick.expense` / `budget.quick.income`; FR Recette), numeric keypad with `tabIndex={-1}` (`aria-hidden="true"`), submit label `budget.quick.submitExpense` or `budget.quick.submitIncome` (FR Enregistrer la dépense / la recette).
- **Side** (`.budget-quick__side`) — date, compte, enveloppe, libellé, then last 10 transactions (`RECENT_LIMIT = 10`, meta `budget.quick.recentLimit`). Each recent row shows `BudgetKindChip` (including Virement via `resolveTransactionKind`), a signed amount (income positive, otherwise negative), and Retirer (`budget.quick.remove`).

Active options come from Auto-CRUD list routes with `appendDomainParam(..., [['active', '=', true]])` on `/api/budget/accounts/` and `/api/budget/envelopes/`. Submit calls `createModelRecord('budget.transaction', { name, date, amount, kind, account_id: number, envelope_id })` (`envelope_id` is `null` when unset). After success it resets amount, name, and envelope, and keeps account and date. Changing envelope sets `kind` locally from the selected envelope (no `/onchange/` call). Unlink is `POST /api/budget/transactions/unlink/` with `{ ids }`. When `accounts.length === 0`, copy is `budget.quick.noAccounts` (admin must create a compte) and submit is disabled (`formDisabled` also covers `loadStatus !== 'ready'` and `submitting`). Header subtitle is `budget.quick.subtitle`.

**Styles.** `styles/budget.css` (already in `manifest["styles"]`) uses BEM prefix `budget-` and tokens `var(--color-surface)`, `var(--radius-lg)`. Dashboard and quick pages set `overflow-y: auto`. At `max-width: 720px`, hero, main, quick form, quick fields, and skeleton hero collapse to a single column. Upcoming is never hidden. Selection list cells for `kind` pick up `.field-selection--expense|income|transfer` chip colors.

### 4. Generic list/form pages

Each list/form pair declares `model: 'budget.*'` and default-exports `ModelListPage` or `ModelFormPage`. Forms use a two-column header (`pos: 'left' | 'right' | 'full'`). Non-stored aggregates appear in `fields` for display and must not be added to `search` (list domains cannot filter or sort them; see [`./models.md`](./models.md)). List pages side-effect-import `./budgetUi` so named widgets register in that lazy chunk (`kind` list chips themselves come from `SelectionField` + `budget.css`).

| File | `pageDefinition.id` | Path | `model` |
|------|---------------------|------|---------|
| `AccountList.tsx` / `AccountForm.tsx` | `budget.account.list` / `.form` | `/budget/accounts`, `/budget/accounts/:id` | `budget.account` |
| `EnvelopeList.tsx` / `EnvelopeForm.tsx` | `budget.envelope.list` / `.form` | `/budget/envelopes`, `/budget/envelopes/:id` | `budget.envelope` |
| `EnvelopePeriodList.tsx` / `EnvelopePeriodForm.tsx` | `budget.envelope.period.list` / `.form` | `/budget/envelope-periods`, `/budget/envelope-periods/:id` | `budget.envelope.period` |
| `TransactionList.tsx` / `TransactionForm.tsx` | `budget.transaction.list` / `.form` | `/budget/transactions`, `/budget/transactions/:id` | `budget.transaction` |
| `RecurringPaymentList.tsx` / `RecurringPaymentForm.tsx` | `budget.recurring.payment.list` / `.form` | `/budget/recurring-payments`, `/budget/recurring-payments/:id` | `budget.recurring.payment` |

**Accounts.** List fields: `name`, `account_type`, `bank_name`, `balance`, `savings_goal`, `{ name: 'savings_progress', widget: 'budget_progress' }`, `active`. Search: `name` `ilike`, `account_type` `=`, `bank_name` `ilike`, `active` `=`. Non-stored `balance` / `savings_progress` are displayed, not searched. Form tab `budget.account.form.tab.transactions` (label Transactions) holds `transaction_ids` (`widget: 'one2many_list'`, `options.edit: 'readonly'`).

**Envelopes.** List fields include `current_actual` / `current_remaining` / `{ name: 'current_percent', widget: 'budget_progress' }` (display only, not in search). Search: `name` `ilike`, `kind`, `periodicity`, `active`. Form tab `budget.envelope.form.tab.periods` (label Périodes) holds `period_ids` (`one2many_list`, `options.edit: 'readonly'`).

**Envelope periods.** Not in `menus.yaml` (intentional). Search: `name` `ilike`, `envelope_id` `=`, `date_start` `=`. Non-stored actuals (`amount_actual`, `amount_remaining`, `{ name: 'consumption_percent', widget: 'budget_progress' }`) are displayed, not searched. The form is a writable generic form; `name` is computed/stored and the actuals are computed/non-stored.

**Transactions.** List fields: `date`, `name`, `kind`, `amount`, `account_id`, `counterpart_account_id`, `envelope_id`, `{ name: 'signed_amount', widget: 'budget_signed' }`. Search: `name` `ilike`, `date`, `account_id`, `envelope_id`, `kind`, `counterpart_account_id`. Form `counterpart_account_id` domain is `[['id', '!=', { ref: 'account_id' }]]`. Counterpart and envelope always show (no `invisible` attrs). `envelope_period_id` and `signed_amount` are ORM-readonly/computed.

**Recurring payments.** List search: `name` `ilike`, `kind`, `account_id`, `envelope_id`, `frequency`, `active`. Form `counterpart_account_id` uses the same domain as transactions. Tab `budget.recurring.payment.form.tab.transactions` (label Transactions) holds `transaction_ids` (`one2many_list`, readonly). `next_due_date` / `last_generated_date` are readonly on the model. The list side-effect-imports `./budgetUi`; `kind` is the generic `SelectionField` (list/detail: `field-selection field-selection--${key}` plus `data-selection`). `pageDefinition` does **not** set `create: false` — Nouveau stays visible when the user has `perm_create` (Internal does not, because recurring payments are read-only for that group).

### 5. Auto-CRUD

Because these pages declare `model` and a list/form type, `_bind_crud_routes()` binds:

| Model | List / create prefix |
|-------|----------------------|
| `budget.account` | `/api/budget/accounts/` |
| `budget.envelope` | `/api/budget/envelopes/` |
| `budget.envelope.period` | `/api/budget/envelope.periods/` |
| `budget.transaction` | `/api/budget/transactions/` |
| `budget.recurring.payment` | `/api/budget/recurring.payments/` |

`api_prefix_from_model()` partitions on the first `.` and pluralizes the remainder, so `budget.envelope.period` → `budget/envelope.periods` (inner dots stay). Form pages bind `/api/{prefix}/<id>/`; list pages also bind `POST /api/{prefix}/unlink/`. Custom `@route` endpoints remain `GET /api/budget/dashboard/` and `POST /api/budget/generate/` (see [`./api.md`](./api.md)).

The 12 files are already listed in `manifest["pages"]`; converting an existing listed view does not require `cd frontend && npm run generate:addons`. Do not add `budgetUi.tsx` to `pages[]`.

### 6. Menu Tree

```text
budget.menu (Budget, sequence 25)
├── budget.dashboard → budget.dashboard (Tableau de bord, 10)
├── budget.quick → budget.quick (Ajout rapide, 20)
├── budget.transactions → budget.transaction.list (Transactions, 30)
├── budget.envelopes → budget.envelope.list (Enveloppes, 40)
├── budget.recurring → budget.recurring.payment.list (Paiements cycliques, 50)
└── budget.accounts → budget.account.list (Comptes, 60)
```

Menu `page` values are base `pageDefinition.id`s. Extension pages cannot be linked from menus.

### 7. Model access (`data/permissions.yaml`)

Ten `core.model.access` rows (5 models × 2 groups), `noupdate: true`, `yaml_ref` prefix `core.model.access_`. Same schema as `alycante/addons/project/data/permissions.yaml`.

| Group | `budget.transaction` | Other four `budget.*` models |
|-------|----------------------|------------------------------|
| `Administration` | `perm_read` / `perm_write` / `perm_create` / `perm_unlink` | same (full CRUD) |
| `Internal` | full CRUD (quick entry and daily transaction list) | `perm_read` only |

Pages whose `pageDefinition.model` is a `budget.*` name stay visible to `Internal` because every model has `perm_read`. Dashboard and QuickEntry omit `model`, so menu ACL does not hide them. `Internal` cannot create/write accounts, envelopes, periods, or recurring payments at the model-ACL layer; catch-up (`ensure_envelope_periods`) still calls `EnvelopePeriod.get_or_create_for()`, which uses `env[...].create()` and therefore needs `perm_create` on `budget.envelope.period` — Internal users will hit `AccessError` if a missing period must be created during dashboard open or transaction save.

## Invariants & Gotchas

- **Dashboard and QuickEntry omit `model`.** Keep `type: 'list'` and omit `model` so they stay custom pages and do not bind Auto-CRUD. `_apply_filtered_page_fields()` does `env.registry[page.model]` whenever `env` is present and `model` is set.
- **List widgets register in the lazy chunk.** `budget_signed` / `budget_progress` exist only after `budgetUi.tsx` has loaded. Keep the `import './budgetUi'` side-effect on list pages that declare those widgets. Do not add `budgetUi.tsx` to `manifest["pages"]` (it has no `pageDefinition`).
- **Over-budget is `current_percent > 100`.** Equality at 100 with remaining ≤ 0 is **reached**, not over. Do not hide the upcoming section; empty copy stays in the DOM.
- **Quick entry does not call `/onchange/`.** Envelope change sets `kind` from the selected envelope in local state. `account_id` is posted as a number (not a `{id, display_name}` object). `resolveTransactionKind` treats `kind === 'transfer'` **or** a counterpart account as a transfer (Virement chip). Empty accounts disable submit; copy tells an admin to create a compte. Keypad buttons stay `tabIndex={-1}`.
- **Generate from the dashboard POSTs `{}`.** The UI does not send `until` or `payment_ids`; the API treats a missing/empty body as today / auto-generate (see [`./api.md`](./api.md)). Silent refetch after generate skips the skeleton.
- **Empty dashboard copy has no `/new` links.** Empty states are text only (`budget.dashboard.noAccounts` / `noSavings` / `noEnvelopes` / `noUpcoming`).
- **RecurringPaymentList does not set `create: false`.** Nouveau visibility still comes from `perm_create`.
- **Non-stored aggregates must not be in `search`.** List pages display `balance` / `savings_progress`, envelope `current_actual` / `current_remaining` / `current_percent`, and period `amount_actual` / `amount_remaining` / `consumption_percent`; they omit those keys from `search`.
- **Envelope-period pages are not in `menus.yaml`.** Intentional. Auto-CRUD still binds `/api/budget/envelope.periods/`; the envelope form's Périodes tab is the in-app entry point.
- **Do not add `controllers/__init__.py`.** The loader imports every `controllers/*.py` (`all_modules=True`); an `__init__.py` would double-register `@route`.
- **`permissions.yaml` uses `noupdate: true` and `yaml_ref` prefix `core.model.access_`.** Upgrade skips existing rows. `CoreModelAccess.create()` requires a `core.model` row for `model_name` (created at install from the registered classes before YAML load).
- **Model prefix must stay `budget.`** so `uninstall_module()` can `unregister_prefix("budget.")` and drop `budget_*` tables.
- **Regenerate frontend globs after adding TSX/CSS**: `cd frontend && npm run generate:addons` (also run by `npm run dev` / `npm run build`). Not needed when only editing an already-listed `pages[]` file.

## How to Extend or Modify

1. Adjust `fields`, `search`, and `tabs` on the matching list/form `pageDefinition`. Keep non-stored aggregates out of `search`. Declare `{ name, widget: 'budget_signed' | 'budget_progress' }` where those cells should render, and keep `import './budgetUi'` on that list file. Do not set `model` on `BudgetDashboard.tsx` or `QuickEntry.tsx`. Do not set `create: false` on `RecurringPaymentList` unless Nouveau should be hidden for every group.
2. Edit `BudgetDashboard.tsx` or `QuickEntry.tsx` without setting `model` (keep `type: 'list'`). Shared money/chip/bar helpers live in `budgetUi.tsx`. Dashboard load/generate stay on `GET /api/budget/dashboard/` and `POST /api/budget/generate/` with `{}` (see [`./api.md`](./api.md)). Keep the upcoming section in the tree even when empty. Quick entry creates via `createModelRecord('budget.transaction', …)` and lists/unlinks through Auto-CRUD `/api/budget/transactions/`. Put new UI strings under `budget.dashboard` / `budget.quick` / `budget.kind` in `frontend/src/i18n/locales/en/common.json` and `fr/common.json`; extend `frontend/tests/budget/budgetUi.test.tsx` (and `frontend/tests/core/fields/FieldValue.test.tsx` for named widgets / `data-selection`).
3. New named field widgets: add the component in `budgetUi.tsx`, register it inside `registerBudgetWidgets()`, and declare `widget` on the list `pageDefinition`. Do not hard-code addon widgets into `TYPE_COMPONENTS` (see [`../frontend/fields-and-relational-widgets.md`](../frontend/fields-and-relational-widgets.md)).
4. Adjust `data/permissions.yaml` (`noupdate: true`, `yaml_ref` prefix `core.model.access_`). Keep one row per `(model_name, group_name)`. New rows are created on `-u budget`; existing `yaml_ref` rows are left untouched.
5. Sync and install: `python cli/modules sync` then `python cli/modules -i budget` (or `-u budget` after it is installed). See [`./models.md`](./models.md) for ORM field and hook changes, and [`./api.md`](./api.md) for new `@route` endpoints.
