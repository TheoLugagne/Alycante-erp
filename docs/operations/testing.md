# Testing Guide (Backend `pytest` & Frontend `vitest`)

## Purpose & Scope

This document describes how the backend (`pytest`) and frontend (`vitest`) test suites are configured, structured, and executed in Alycante, including patterns for testing the custom ORM, filestore, and DRF views without requiring a shared stateful PostgreSQL database.

## Key Files & Symbols

- `pyproject.toml` — Configures `[tool.pytest.ini_options]` with `testpaths = ["tests"]` and `pythonpath = ["."]`.
- `tests/conftest.py` — Configures minimal in-memory Django settings (`settings.configure(...)` + `django.setup()`) before test collection.
- `tests/test_*.py` — Backend test modules covering ORM, filestore, module lifecycle, HTTP views, and addons.
- `frontend/package.json` — Defines `"test": "vitest run"` and `"test:watch": "vitest"`.
- `frontend/vite.config.ts` — Configures `test.environment = 'node'`, `test.include = ['tests/**/*.test.ts', 'tests/**/*.test.tsx']`, and `test.setupFiles = ['tests/setupI18n.ts']`.
- `frontend/tests/setupI18n.ts` — Initializes `i18next` with `en` and `fr` translation resources before frontend tests run.

## Architecture & Data Flow

### Backend Testing (`pytest`)

#### Running Backend Tests

From the project root (with `.venv` active):
```bash
# Run the entire backend suite
.venv/bin/pytest

# Run a single test file or test function
.venv/bin/pytest tests/test_compute.py
.venv/bin/pytest tests/test_orm_filestore.py -k test_create_read_write_roundtrip
```

#### How `tests/conftest.py` Works

`tests/conftest.py` runs `settings.configure(...)` and `django.setup()` with:
- `INSTALLED_APPS`: `["django.contrib.contenttypes", "django.contrib.sessions", "rest_framework"]`
- `SESSION_ENGINE`: `"django.contrib.sessions.backends.signed_cookies"`
- `REST_FRAMEWORK`: `{"UNAUTHENTICATED_USER": None}`
- `PASSWORD_HASHERS`: `["django.contrib.auth.hashers.PBKDF2PasswordHasher"]`

Notice that `api.apps.ApiConfig` is **not** in `tests/conftest.py` `INSTALLED_APPS`, and `conftest.py` does **not** open a PostgreSQL connection. Most backend tests run completely in-memory using isolated `ModelRegistry` instances and mock/in-memory cursors.

#### Key Backend Test Patterns

1. **Isolated `ModelRegistry` pattern** (used in `test_compute.py`, `test_onchange.py`, `test_domains.py`, `test_model_inheritance.py`, `test_relational_*.py`):
   - Instantiate a local `reg = ModelRegistry()`.
   - Declare test `Model` subclasses with `_registry = reg` (so the global `alycante.orm.models.registry` is not mutated).
   - Call `reg.resolve_inheritance()` to run extension/classical/delegation merges and all 4 validation passes (`validate_relational_fields`, `validate_computed_fields`, `validate_onchange_handlers`, `validate_filestore_fields`).
   - Pass a mock cursor or in-memory cursor (`MagicMock()`) to `Environment(mock_cr, uid=1, registry=reg)`: because `mock_cr` is not an instance of `alycante.sql_db.Connection`, `env.cr` returns `mock_cr` directly without calling `db_connect()`.
2. **Filestore testing pattern** (used in `test_filestore.py`, `test_orm_filestore.py`, `test_document_filestore.py`):
   - Use pytest's `tmp_path` and `monkeypatch` fixtures to isolate on-disk storage per test:
     ```python
     monkeypatch.setenv("DATA_DIR", str(tmp_path))
     monkeypatch.setenv("DB_NAME", "testdb")
     ```
   - `get_filestore()` will read/write under `tmp_path / "testdb" / ...`.
3. **DRF & ACL view testing pattern** (used in `test_access.py`, `test_list_column_api.py`, `test_list_search_domain.py`, `test_budget_api.py`):
   - Build requests with `rest_framework.test.APIRequestFactory`.
   - Attach signed-cookie sessions via `request.session = SessionStore()` and `login_user(request, user_id)`.
   - Patch `alycante.http.views.get_env` (or `api.alycante.get_env`) to return a controlled `Environment`.
   - For budget HTTP tests, also patch `ensure_envelope_periods` / `generate_due_payments` on `alycante.addons.budget.controllers.budget_api`.
4. **Budget calendar, catch-up, and amount-compute pattern** (used in `test_budget_recurrence.py`, `test_budget_generation.py`, `test_budget_amounts.py`; none of these hit PostgreSQL):
   - **Pure calendar helpers** (`test_budget_recurrence.py`, `test_calendar_occurrences.py`, `test_calendar_ics.py`): import `period_bounds` / `next_occurrence` from `alycante.addons.budget.models.recurrence`, or `occurrences_in_window` from `alycante.addons.calendar.models.occurrences`, and assert windows with no database. Calendar occurrence tests also script `search` / `read` / `browse` and call the occurrences view with `APIRequestFactory`. ICS tests parse fixture feeds, mock DNS for the SSRF guard, and script `calendar.source` / `calendar.event` for upsert and delete.
   - **FakeEnv catch-up** (`test_budget_generation.py`): an in-memory `FakeEnv` implements `search` / `read` / `create` / `browse` plus an `UPDATE` cursor so `ensure_envelope_periods` and `generate_due_payments` can run without ORM SQL.
   - **Recordset cache + `grouped_sum` cursor** (`test_budget_amounts.py`): call real `_compute_*` methods on `Recordset` cache, with an in-memory `SumCursor` that answers `grouped_sum` SQL for account `balance` and period `amount_actual`.

#### Overview of Backend Test Suites (`tests/`)

| Area | Test Files |
|------|------------|
| ORM Core, Cache & SQL | `test_sql_db.py`, `test_recordset_cache_write.py`, `test_create_readonly_fields.py`, `test_model_yaml_ref.py`, `test_field_metadata_defaults.py` |
| Fields & Filestore | `test_filestore.py`, `test_orm_filestore.py`, `test_richtext_fields.py`, `test_password_field.py` |
| Relational Fields | `test_relational_fields.py`, `test_relational_schema.py`, `test_relational_read.py`, `test_relational_write.py` |
| Compute & Onchange | `test_decorators.py`, `test_compute.py`, `test_onchange.py`, `test_form_triggers_metadata.py` |
| Inheritance & Domains | `test_model_inheritance.py`, `test_domains.py` |
| Auth & Access Control | `test_access.py`, `test_auth.py`, `test_auth_backend.py`, `test_core_users.py` |
| Modules, Seeds & Metadata | `test_modules_sync_install.py`, `test_data_loader.py`, `test_purge_addon_metadata.py`, `test_module_view_refresh.py` |
| Pages, Views & HTTP API | `test_page_inheritance.py`, `test_page_tabs.py`, `test_page_field_pos.py`, `test_page_field_filtering.py`, `test_page_create_flag.py`, `test_page_delete_flag.py`, `test_kanban_page.py`, `test_calendar_page.py`, `test_list_column_api.py`, `test_list_column_sync.py`, `test_list_search_domain.py`, `test_model_unlink_api.py` |
| Addons (`document`, `workspace`, `project`, `budget`, `calendar`, `*_pdf`) | `test_document_filestore.py`, `test_document_pdf_model.py`, `test_document_pdf_api.py`, `test_slash_command_model.py`, `test_slash_command_api.py`, `test_workspace_models.py`, `test_workspace_access.py`, `test_workspace_api.py`, `test_workspace_seed_data.py`, `test_workspace_template_models.py`, `test_workspace_pdf.py`, `test_wikilinks.py`, `test_project_status.py`, `test_project_task_tags.py`, `test_project_task_dependencies.py`, `test_project_workspace.py`, `test_project_workspace_pages.py`, `test_budget_api.py`, `test_budget_recurrence.py`, `test_budget_generation.py`, `test_budget_amounts.py`, `test_calendar_models.py`, `test_calendar_occurrences.py`, `test_calendar_ics.py` |

### Frontend Testing (`vitest`)

#### Running Frontend Tests

From `frontend/`:
```bash
# Run all frontend tests once
cd frontend && npm test

# Run a specific test file
cd frontend && npx vitest run tests/core/ModelFormPage.test.tsx

# Run linter
cd frontend && npm run lint
```

#### Frontend Test Architecture (`frontend/vite.config.ts`)

- **Default environment**: `environment: 'node'` in `frontend/vite.config.ts`, with `jsdom` available for DOM/React component tests.
- **Setup file**: `frontend/tests/setupI18n.ts` initializes `i18next` with English (`en`) and French (`fr`) `common.json` bundles so components using `useTranslation()` render translated strings deterministically.
- **Path aliases**: Tests can import from `@/...` / `@app/...` (`frontend/src/...`) and `@addons/<slug>/...` (`alycante/addons/<slug>/views/...`), resolved identically to the application build by `vite.config.ts`.

## Invariants & Gotchas

- **Do not pollute the global `ModelRegistry` in unit tests**: If a test registers models on the default `alycante.orm.models.registry` without cleaning up, subsequent tests in the same `pytest` worker will see those models during `resolve_inheritance()`. Always pass a local `_registry = reg` (`ModelRegistry()`) or restore the registry after the test.
- **Reset `api.alycante._env` if testing `get_base_env()`**: Call `from api.alycante import reset_env; reset_env()` in test teardown if a test populates the cached `_env` singleton.
- **Regenerate `addonModules.ts` before frontend build/typecheck**: If `frontend/src/generated/addonModules.ts` is missing on a fresh checkout, run `cd frontend && npm run generate:addons` before running `npx tsc -b` or tests that import generated module loaders.

## How to Extend or Modify

- **Add a new backend test**:
  Create `tests/test_<feature>.py`. For ORM logic, create a local `reg = ModelRegistry()`, define `Model` subclasses with `_registry = reg`, call `reg.resolve_inheritance()`, and assert against an `Environment` with a mock or memory cursor. For budget calendar helpers, catch-up, or amount computes, extend `tests/test_budget_recurrence.py`, `tests/test_budget_generation.py`, or `tests/test_budget_amounts.py` (in-memory; no PostgreSQL). For budget HTTP routes, extend `tests/test_budget_api.py`.
- **Add a new frontend test**:
  Create `frontend/tests/<domain>/<feature>.test.ts` (or `.test.tsx`) and run `cd frontend && npx vitest run tests/<domain>/<feature>.test.ts`.
