# Alycante frontend

React 19 + TypeScript + Vite shell for the Alycante platform. The UI loads menus, pages, and addon styles from the Django API, then lazy-loads addon TSX/CSS from paths configured in the project `.env`.

## Prerequisites

- Node.js with `npm`
- Backend running on **http://127.0.0.1:8000** (or adjust the Vite proxy in `vite.config.ts`)
- Project `.env` at the repository root (see [Configuration](../docs/operations/configuration.md))

## Scripts

| Script | Purpose |
|--------|---------|
| `npm run generate:addons` | Read `ALYCANTE_ADDONS_PATH` / `CUSTOM_ADDONS_PATH` from `.env` and write `src/generated/addonModules.ts` |
| `npm run dev` | Regenerate addon modules, then start Vite on **http://localhost:5173** |
| `npm run build` | Regenerate addon modules, typecheck, production build to `dist/` |
| `npm run test` | Run frontend unit tests (Vitest) |
| `npm run test:watch` | Run Vitest in watch mode |

`dev` and `build` always run `generate:addons` first. Setup scripts (`setup/install.sh`, `setup/deploy.sh`) call the same step after `npm install`.

## Addon paths

Addon discovery is **not** hardcoded in source files. Both backend and frontend resolve addon directories from `.env`:

| Variable | Default | Role |
|----------|---------|------|
| `ALYCANTE_ADDONS_PATH` | `alycante/addons` | Built-in platform and reference addons |
| `CUSTOM_ADDONS_PATH` | `addons` (optional) | Extra addon tree for instance-specific modules |

After changing either path, regenerate the frontend module map:

```bash
npm run generate:addons
```

Generated output: `src/generated/addonModules.ts` (do not edit by hand).

## Startup flow

1. `App.tsx` fetches `/api/menus/`, `/api/pages/`, and `/api/styles/` in parallel
2. `discoverPages()` lazy-loads addon TSX via `getPageModuleLoader()` from the generated module map
3. `discoverStyles()` imports manifest-declared addon CSS the same way
4. `AppShell` loads core styles from `src/core/styles/index.css`

See [Frontend architecture](../docs/frontend/shell-and-discovery.md) for details.

## Core layout

```
src/
  core/
    styles/          # split core CSS (base, shell, templates, fields, …)
    discoverPages.ts
    discoverStyles.ts
    templates/       # list/detail/form view shells (stable classes for xpath targets)
    viewInheritance/ # ViewPatchProvider, ViewPatchApplier, applyPatches
    fields/          # field snippet registry
  generated/
    addonModules.ts  # auto-generated import.meta.glob map
scripts/
  generateAddonModules.mjs
vite.addons.ts       # shared .env path resolution for Vite
vite.config.ts
```

## Addon authoring

- **Base pages**: `views/*.tsx` with `pageDefinition` (`id`, `type`, `path`, …)
- **Extension pages**: same folder, `inherit` + `viewPatches` with xpath `target` to patch another page's JSX tree
- **Styles**: `styles/*.css` declared in manifest `styles[]`

See [Views and pages](../docs/pages-and-views/page-definition.md) and [View inheritance](../docs/pages-and-views/view-inheritance.md) for examples, xpath targeting, and patch positions. See [Manifest](../docs/modules/manifest.md) for `pages[]` and `styles[]`.

## Related

- [Documentation Index](../docs/DOCS.md)
- [Configuration](../docs/operations/configuration.md)
- [Setup scripts](../docs/operations/setup-scripts.md)
- [Frontend architecture](../docs/frontend/INDEX.md)
