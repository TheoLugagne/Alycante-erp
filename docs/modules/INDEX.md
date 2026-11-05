# Modules & Addon System — Documentation Index

## Overview

Alycante's functionality is packaged into modular **addons** located under `ALYCANTE_ADDONS_PATH` (`alycante/addons/`) and optionally `CUSTOM_ADDONS_PATH` (`addons/`). Each addon is a directory identified by its folder slug and containing a `__manifest__.py` file that declares dependencies, ORM models, React TSX pages, sidebar menus, CSS stylesheets, and YAML seed data. The module subsystem (`alycante/modules/*.py` and `alycante/cli/modules/*.py`) handles addon discovery, topological dependency resolution, catalog synchronization, installation, schema migration, seed data loading, upgrading, and uninstallation.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./creating-a-module.md`](./creating-a-module.md) | End-to-end guide to creating an addon from scratch: directory layout, `__manifest__.py`, ORM models (`_name`, `_inherit`), TSX list/form/extension views, `menus.yaml`, YAML seed data, CLI installation, and custom HTTP controllers. | Building a new addon module or adding models/views/menus/data to an existing addon. |
| [`./manifest.md`](./manifest.md) | Formal schema for `__manifest__.py` (`name`, `version`, `depends`, `pages`, `menus`, `styles`, `data`), lifecycle phases when each key is read, validation rules, and real examples from built-in addons. | Editing `__manifest__.py`, debugging manifest validation errors, or checking how `pages`, `menus`, `styles`, and `data` are declared. |
| [`./lifecycle.md`](./lifecycle.md) | Addon discovery and lifecycle internals in `alycante/modules/registry.py` and `installation.py`: `discover_addons`, `sync_available_modules`, `install_module`, `upgrade_module`, `uninstall_module` (`purge_addon_metadata`, `drop_addon_tables`, `_installed_dependents`), `get_startup_addon_names`, and `list_module_catalog`. | Modifying module install/upgrade/uninstall behavior, investigating dependency or table-drop errors, or understanding how addons load at startup vs runtime. |
| [`./seed-data.md`](./seed-data.md) | YAML seed data loader (`alycante/modules/data_loader.py`): block schema (`model`, `noupdate`, `records`), record identity (`id` vs `yaml_ref`, `{model_name}_{id}` auto-generation), duplicate protection, and `{ ref: ... }` relational resolution across records and addons. | Authoring or debugging `data/*.yaml` seed files, linking records with `{ ref: ... }`, or understanding `noupdate: true` behavior during module upgrades. |
| [`./cli.md`](./cli.md) | Module management CLI (`cli/modules`, `alycante/cli/modules/`): commands (`help`, `list`, `sync`, `install`, `uninstall`, `upgrade`), single-letter and `-x` dash shortcuts, `--json` output, and exit codes. | Running module operations from the terminal or scripts, or extending the `alycante-modules` CLI parser and formatters. |
