# Translations

Alycante uses two developer-maintained translation layers:

- **Frontend (React):** [i18next](https://www.i18next.com/) JSON catalogs in `frontend/src/i18n/locales/`
- **Backend (Python/API):** GNU gettext `.po` files compiled to `locale/<lang>/LC_MESSAGES/alycante.mo`

English is the source language in code. French (`fr`) is the first additional locale.

## Adding a frontend string

1. Wrap UI text with `useTranslation()` in components or `t()` from `@/i18n/translate` in non-React modules.
2. Add the English key to `frontend/src/i18n/locales/en/common.json`.
3. Add the French translation to `frontend/src/i18n/locales/fr/common.json`.
4. Optionally run extraction to sync keys:

```bash
cd frontend && npm run i18n:extract
```

## Adding a backend string

1. Wrap user-facing text with `_()` from `alycante.i18n` (or `django.utils.translation.gettext`).
2. For metadata served via API (field labels, page names, menus), keep English in source files; translation happens at serialization time when `Accept-Language` is set.
3. Extract and update catalogs:

```bash
make i18n-extract
make i18n-compile
```

Per-addon overrides can live in `alycante/addons/<addon>/i18n/fr.po` and be merged into the master catalog during extraction.

## Locale selection

Priority order:

1. User override in `localStorage` (`alycante.locale`)
2. Instance default from `core.parameters.default_language`
3. Browser language
4. Fallback: `en`

When saving **Parameters → General**, or after a module **install / upgrade / uninstall**, the app performs a full page reload so routes, menus, styles, and locale all re-bootstrap from the server.

## Commands

| Command | Description |
|---------|-------------|
| `make i18n-extract` | Extract Python strings to `.pot`, update `locale/fr/`, extract frontend keys |
| `make i18n-compile` | Compile `.po` files to `.mo` for runtime |
| `make i18n` | Extract and compile |

After changing backend translations, restart the Django server so gettext reloads message catalogs.
