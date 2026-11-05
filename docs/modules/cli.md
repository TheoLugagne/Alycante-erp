# Module Management CLI (`cli/modules`)

## Purpose & Scope

The `alycante-modules` command-line tool (`cli/modules` and `alycante/cli/modules/`) manages the addon catalog and module lifecycle (`help`, `list`, `sync`, `install`, `uninstall`, `upgrade`) directly against PostgreSQL using a standalone ORM bootstrap (`get_cli_env()`). It calls the exact same functions in `alycante/modules/installation.py` as the REST API and web UI.

## Key Files & Symbols

- `cli/modules` — Executable wrapper script at the repository root that invokes `alycante.cli.modules.__main__.main()`.
- `alycante/cli/_env.py` — `get_cli_env(*, init_db=None)`, `_init_db_enabled()`: Calls `alycante.bootstrap(init_db=...)` (respecting `ALYCANTE_INIT_DB`, default `True`) without starting Django's HTTP server.
- `alycante/cli/modules/__main__.py` — `_COMMAND_SHORTCUTS`, `_expand_command_shortcuts()`, `build_parser()`, `main()`.
- `alycante/cli/modules/help.py` — `add_parser()`, `run()`.
- `alycante/cli/modules/list.py` — `add_parser()`, `run()`: Calls `list_module_catalog(env)`.
- `alycante/cli/modules/sync.py` — `add_parser()`, `run()`: Calls `sync_available_modules(env)`.
- `alycante/cli/modules/install.py` — `add_parser()`, `run()`: Calls `install_module(env, args.slug)`.
- `alycante/cli/modules/uninstall.py` — `add_parser()`, `run()`: Calls `uninstall_module(env, args.slug)`.
- `alycante/cli/modules/upgrade.py` — `add_parser()`, `run()`: Calls `upgrade_module(env, args.slug)`.
- `alycante/cli/modules/_format.py` — `format_version()`, `print_catalog()`, `print_entry()`.

## Architecture & Data Flow

### 1. Invocation & Shortcut Expansion

The CLI can be run in three ways:
- `python cli/modules <COMMAND> [args...]`
- `python -m alycante.cli.modules <COMMAND> [args...]`
- `alycante-modules <COMMAND> [args...]` (when installed via `pip install -e .`)

Before passing `argv` to `argparse`, `_expand_command_shortcuts(argv)` in `alycante/cli/modules/__main__.py` rewrites `argv[0]` if it matches `_COMMAND_SHORTCUTS`, while each subparser also registers a single-letter alias:

| Full Command | Single-Letter Alias | Dash Shortcut (`argv[0]`) | Arguments | Backend Function |
|--------------|---------------------|---------------------------|-----------|------------------|
| `help` | `h` | `-h` | `[COMMAND]` | `build_parser().print_help()` |
| `list` | `l` | `-l` | `[--json]` | `list_module_catalog(env)` |
| `sync` | `s` | `-s` | *(none)* | `sync_available_modules(env)` |
| `install` | `i` | `-i` | `<slug> [--json]` | `install_module(env, slug)` |
| `uninstall` | `d` | `-d` | `<slug> [--json]` | `uninstall_module(env, slug)` |
| `upgrade` | `u` | `-u` | `<slug> [--json]` | `upgrade_module(env, slug)` |

Note: Because `-h` is in `_COMMAND_SHORTCUTS`, running `python cli/modules -h` expands to `help` (invoking `help.run`) rather than `argparse`'s default `-h` handler, and `python cli/modules help -u` expands `-u` to `upgrade` to print subparser help for `upgrade`.

### 2. Output Formatting & `--json` Flag (`_format.py`)

- **`--json` flag**: Supported on `list`, `install`, `uninstall`, and `upgrade` (not on `sync` or `help`). Serializes the catalog list (`print_catalog(..., as_json=True)`) or single module entry dict (`print_entry(..., as_json=True)`) with `json.dumps(..., indent=2, sort_keys=True)`.
- **Human-readable table (`print_catalog`)**:
  - Prints columns `SLUG`, `NAME`, `VERSION`, `STATE`, `DEPENDS`.
  - `format_version(entry)`: When `state == "installed"` and `installed_version != version` (both strings), formats as `"{installed_version} → {available_version}"` to highlight pending upgrades; otherwise returns `version` or `installed_version` or `"—"`.

### 3. Exit Codes

| Exit Code | Condition |
|-----------|-----------|
| `0` | Command succeeded. |
| `1` | `AlycanteError` raised by the ORM/module layer (prints `Error: <message>` to stdout in `list`/`sync`/`install`/`uninstall`/`upgrade`), or unknown target command passed to `help` (prints to stderr). |
| `2` | `argparse` CLI syntax error (missing required `COMMAND` or `slug`, or unrecognized flag). |

## Invariants & Gotchas

- **Dash shortcuts only expand at `argv[0]`**: `_expand_command_shortcuts()` only transforms `argv[0]` (plus `args.target` inside `help.run`). Passing `python cli/modules --json -l` will fail with exit code `2` because `-l` is not at index 0; always pass the command first: `python cli/modules -l --json`.
- **`AlycanteError` messages print to `stdout` in action commands**: `list.py`, `sync.py`, `install.py`, `uninstall.py`, and `upgrade.py` use `print(f"Error: {exc}", flush=True)` (stdout) and return `1`, whereas `help.py` prints unknown command errors to `sys.stderr`.
- **In-process Django state**: The CLI runs in its own Python process via `get_cli_env()`. If a Django server is concurrently running, CLI module changes update PostgreSQL tables and metadata rows, but the running Django process's in-memory `route_registry`/`page_registry` will only update after a server reload or an API-triggered rebind.

## How to Extend or Modify

- **Adding a new CLI subcommand**:
  1. Create `alycante/cli/modules/<cmd>.py` defining `add_parser(subparsers)` (setting `aliases=[...]` and `parser.set_defaults(handler=run)`) and `run(args: argparse.Namespace) -> int`.
  2. Register the dash shortcut in `_COMMAND_SHORTCUTS` and call `<cmd>.add_parser(subparsers)` in `build_parser()` inside `alycante/cli/modules/__main__.py`.
- **See also**: [`./lifecycle.md`](./lifecycle.md), [`./manifest.md`](./manifest.md), and [`./creating-a-module.md`](./creating-a-module.md).
