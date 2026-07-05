# CLI

Command-line tools manage Alycante modules without using the web UI or REST API. They use the same ORM bootstrap as the Django server (`alycante.bootstrap()`).

## Prerequisites

- Python 3.12+
- PostgreSQL configured in `.env` (`DB_*`)
- Optional Alycante variables: `ALYCANTE_ADDONS_PATH`, `CUSTOM_ADDONS_PATH`, `ALYCANTE_ADDONS`, `ALYCANTE_INIT_DB`

See [Configuration](configuration.md) for all environment variables.

## Running commands

Three equivalent ways to invoke the module CLI:

```bash
# Without pip install (from repository root)
python cli/modules COMMAND [args…]

# Python module
python -m alycante.cli.modules COMMAND [args…]

# After pip install -e .
alycante-modules COMMAND [args…]
```

## Shortcuts

Each command accepts a **full name**, a **single-letter alias**, or a **dash shortcut**:

| Command | Alias | Shortcut | Description |
|---------|-------|----------|-------------|
| `help` | `h` | `-h` | Show usage (global or per command) |
| `list` | `l` | `-l` | List module catalog |
| `sync` | `s` | `-s` | Sync disk manifests → `core.module` |
| `install` | `i` | `-i` | Install a module |
| `uninstall` | `d` | `-d` | Uninstall a module |
| `upgrade` | `u` | `-u` | Upgrade an installed module |

Examples:

```bash
python cli/modules -l
python cli/modules l
python cli/modules list

python cli/modules -i demo
python cli/modules h install
python cli/modules help -u
```

## Commands

### `help`

Shows CLI usage. Without arguments, lists all commands. With a command name (or alias), shows detailed help for that command.

```bash
python cli/modules help
python cli/modules h install
python cli/modules -h
```

### `list`

Lists all known modules with installation state, version, and dependencies.

```bash
python cli/modules list
python cli/modules -l --json
```

Text output columns:

| Column | Content |
|--------|---------|
| SLUG | Module identifier (e.g. `demo`) |
| NAME | Display name from manifest |
| VERSION | Available version; shows `installed → available` when they differ |
| STATE | `installed` or `uninstalled` |
| DEPENDS | Dependencies from `__manifest__.py` |

### `sync`

Creates or updates `core.module` rows from addon directories on disk. Does not load code or install modules.

```bash
python cli/modules sync
python cli/modules -s
```

Use after adding a new addon or changing `name` / `version` in a manifest.

### `install`

Installs a module by slug:

1. Verifies discoverable and dependencies installed
2. Loads Python code, views, and HTTP controllers
3. Creates ORM tables (`init_registry`)
4. Loads manifest `data` YAML files
5. Sets `core.module.installation` state to `installed`

```bash
python cli/modules install demo
python cli/modules -i demo
python cli/modules i demo --json
```

The `core` module is always considered installed; installing it explicitly only ensures its database record exists.

### `uninstall`

Uninstalls an installed module:

1. Fails if installed modules depend on it
2. Fails for `core`
3. Drops ORM tables for the module
4. Unregisters models from memory
5. Sets state to `uninstalled`

```bash
python cli/modules uninstall demo
python cli/modules -d demo
```

### `upgrade`

Upgrades an already installed module:

1. Reloads Python code
2. Syncs schema (`sync_registry` — new tables and columns)
3. Reloads manifest data (respects `noupdate` flags)
4. Updates `installed_version`

```bash
python cli/modules upgrade demo
python cli/modules -u demo
python cli/modules u demo --json
```

## `--json` option

Available on `list`, `install`, `uninstall`, and `upgrade`. Outputs JSON for scripting:

```bash
python cli/modules -l --json
python cli/modules -i demo --json | jq .slug
```

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Business error (`AlycanteError`) or unknown command in `help` |
| `2` | Argparse error (missing or invalid arguments) |

Business errors print to stderr, for example:

- Missing dependency at install time
- Module not discoverable
- Attempt to uninstall `core`
- Installed dependents blocking uninstall

## API and UI mapping

The CLI calls the same functions as the REST API and the **Modules** UI in `core`:

| CLI | API | Python function |
|-----|-----|-----------------|
| `list` | `GET /api/modules/` | `list_module_catalog()` |
| `sync` | — | `sync_available_modules()` |
| `install` | `POST /api/modules/<slug>/install/` | `install_module()` |
| `uninstall` | `POST /api/modules/<slug>/uninstall/` | `uninstall_module()` |
| `upgrade` | `POST /api/modules/<slug>/upgrade/` | `upgrade_module()` |

If Django was already running with a cached ORM environment before a CLI operation, restart `runserver` so routes and menus reflect the new state.

## Code layout

```
cli/
  modules                 # executable wrapper script

alycante/cli/
  _env.py                 # ORM bootstrap for CLI
  modules/
    __main__.py           # argparse entry point
    list.py
    sync.py
    install.py
    uninstall.py
    upgrade.py
    help.py
    _format.py            # terminal / JSON formatting
```

## Common workflows

**First install of `demo` on a fresh instance:**

```bash
python cli/modules sync
python cli/modules -l
python cli/modules -i demo
python cli/modules -l
```

**Upgrade after code or manifest changes:**

```bash
python cli/modules -u demo
```

**Remove a module (uninstall dependents first):**

```bash
python cli/modules -d demo
```

## Related

- [Module lifecycle](architecture/module-lifecycle.md)
- [Creating a module](creating-a-module.md)
- [Configuration](configuration.md)
