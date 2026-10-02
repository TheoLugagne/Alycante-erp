"""Sync ORM and view metadata into ``core.model``, ``core.field``, ``core.page``, list columns, and menus."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from alycante.exceptions import AlycanteError
from alycante.http.pages import (
    page_registry,
    view_menu_registry,
)
from alycante.orm.fields_relational import _RelationalField
from alycante.orm.fields_selection import Selection
from alycante.orm.models import Model

if TYPE_CHECKING:
    from alycante.http.pages import PageDefinition, ViewMenuDefinition
    from alycante.orm.environments import Environment

_syncing_metadata = False


def is_syncing_metadata() -> bool:
    """True while ``sync_metadata`` is running (startup DB upsert, not user edits)."""
    return _syncing_metadata


def _addon_from_model_name(model_name: str) -> str:
    addon, _, _rest = model_name.partition(".")
    return addon


def _module_id_by_slug(env: Environment, slug: str) -> int | None:
    modules = env["core.module"].search([("slug", "=", slug)], limit=1)
    return modules.id if modules else None


def _core_model_id_by_name(env: Environment, model_name: str) -> int | None:
    records = env["core.model"].search([("name", "=", model_name)], limit=1)
    return records.id if records else None


def _core_page_id_by_page_id(env: Environment, page_id: str) -> int | None:
    records = env["core.page"].search([("page_id", "=", page_id)], limit=1)
    return records.id if records else None


def _related_model_name(field: Any) -> str | None:
    if not isinstance(field, _RelationalField):
        return None
    target = field.model
    if isinstance(target, str):
        return target
    name = getattr(target, "_name", None)
    return name if isinstance(name, str) else None


def _selection_options_json(field: Any) -> str | None:
    if not isinstance(field, Selection):
        return None
    payload = [{"value": key, "label": label} for key, label in field.selection]
    return json.dumps(payload, ensure_ascii=False)


def _fields_config_json(fields: list[str]) -> str | None:
    if not fields:
        return None
    payload = [{"name": name} for name in fields]
    return json.dumps(payload, ensure_ascii=False)


def _json_or_none(value: dict[str, Any] | list[Any]) -> str | None:
    if not value:
        return None
    return json.dumps(value, ensure_ascii=False)


def _model_row_vals(
    model_cls: type[Model],
    *,
    module_ids: dict[str, int | None],
) -> dict[str, Any]:
    model_name = model_cls._name
    if not model_name:
        raise AlycanteError(f"Model {model_cls.__name__!r} has no _name.")

    addon = _addon_from_model_name(model_name)
    return {
        "name": model_name,
        "table": model_cls._table,
        "description": model_cls._description,
        "module_id": module_ids.get(addon),
    }


def _field_row_vals(
    env: Environment,
    model_name: str,
    field_name: str,
    field: Any,
    *,
    model_ids: dict[str, int | None],
) -> dict[str, Any]:
    core_model_id = model_ids.get(model_name)
    if core_model_id is None:
        raise AlycanteError(
            f"Cannot sync field {model_name}.{field_name}: core.model row is missing."
        )

    related_name = _related_model_name(field)
    related_model_id = model_ids.get(related_name) if related_name else None

    return {
        "name": field_name,
        "model_id": core_model_id,
        "field_type": field._type,
        "string": field.string,
        "required": bool(field.required),
        "readonly": bool(field.readonly),
        "store": bool(field.store),
        "index": bool(field.index),
        "related_model_id": related_model_id,
        "selection_options": _selection_options_json(field),
    }


def sync_models_and_fields(env: Environment, addon_names: list[str]) -> None:
    """Upsert ``core.model`` and ``core.field`` rows from the live ORM registry."""
    addon_set = set(addon_names)
    CoreModel = env["core.model"]
    CoreField = env["core.field"]

    module_ids: dict[str, int | None] = {
        slug: _module_id_by_slug(env, slug) for slug in addon_set
    }

    registry_models: list[tuple[str, type[Model]]] = []
    for model_name, model_cls in env.registry.items():
        if _addon_from_model_name(model_name) in addon_set:
            registry_models.append((model_name, model_cls))

    for model_name, model_cls in registry_models:
        addon = _addon_from_model_name(model_name)
        if module_ids.get(addon) is None:
            raise AlycanteError(
                f"Cannot sync model {model_name!r}: module {addon!r} is not registered."
            )

        vals = _model_row_vals(
            model_cls,
            module_ids=module_ids,
        )
        existing = CoreModel.search([("name", "=", model_name)], limit=1)
        if existing:
            existing.write(vals)
        else:
            CoreModel.create(vals)

    model_ids: dict[str, int | None] = {
        model_name: _core_model_id_by_name(env, model_name)
        for model_name, _model_cls in registry_models
    }

    for model_name, model_cls in registry_models:
        synced_field_names: set[str] = set()
        for field_name, field in model_cls._fields.items():
            synced_field_names.add(field_name)
            vals = _field_row_vals(
                env,
                model_name,
                field_name,
                field,
                model_ids=model_ids,
            )
            core_model_id = model_ids[model_name]
            existing = CoreField.search(
                [("model_id", "=", core_model_id), ("name", "=", field_name)],
                limit=1,
            )
            if existing:
                existing.write(vals)
            else:
                CoreField.create(vals)

        core_model_id = model_ids.get(model_name)
        if core_model_id is None:
            continue
        stale_fields = CoreField.search([("model_id", "=", core_model_id)])
        for field_record in stale_fields:
            rows = field_record.read(["name"])
            if rows[0]["name"] not in synced_field_names:
                field_record.unlink()

    synced_model_names = {model_name for model_name, _ in registry_models}
    for addon in addon_set:
        module_id = module_ids.get(addon)
        if module_id is None:
            continue
        stale_models = CoreModel.search([("module_id", "=", module_id)])
        for model_record in stale_models:
            rows = model_record.read(["name"])
            model_name = rows[0]["name"]
            if model_name not in synced_model_names:
                fields = CoreField.search([("model_id", "=", model_record.id)])
                if fields:
                    fields.unlink()
                model_record.unlink()


def _fields_config_json_from_page(page: PageDefinition) -> str | None:
    if page.field_specs:
        return _json_or_none(page.field_specs)
    return _fields_config_json(page.fields)


def _page_row_vals(
    page: PageDefinition,
    *,
    model_ids: dict[str, int | None],
) -> dict[str, Any]:
    model_id = None
    if page.model:
        model_id = model_ids.get(page.model)

    return {
        "page_id": page.page_id,
        "name": page.name or page.page_id,
        "page_type": page.type,
        "path": page.path,
        "addon": page.addon,
        "component": page.component,
        "model_id": model_id,
        "fields_config": _fields_config_json_from_page(page),
        "search_config": _json_or_none(page.search),
        "actions_config": _json_or_none(page.actions),
        "api_prefix": page.api_prefix,
        "api_route": page.api_route,
    }


def _menu_row_vals(
    entry: ViewMenuDefinition,
    *,
    page_ids: dict[str, int | None],
) -> dict[str, Any]:
    page_id = page_ids.get(entry.page) if entry.page else None
    return {
        "entry_id": entry.entry_id,
        "name": entry.name,
        "addon": entry.addon,
        "parent_entry_id": entry.parent_id,
        "page_id": page_id,
        "sequence": entry.sequence,
    }


def _declared_list_field_names(page: PageDefinition) -> list[str]:
    """Field names declared on a list page, in definition order."""
    if page.field_specs:
        raw_names: list[Any] = [
            spec.get("name") if isinstance(spec, dict) else None
            for spec in page.field_specs
        ]
    else:
        raw_names = list(page.fields)

    names: list[str] = []
    seen: set[str] = set()
    for name in raw_names:
        if not isinstance(name, str):
            continue
        cleaned = name.strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        names.append(cleaned)
    return names


def _unlink_list_columns(env: Environment, page_db_ids: list[int]) -> None:
    """Delete every list-column row for the given ``core.page`` ids."""
    if not page_db_ids:
        return
    columns = env["core.page.list.column"].search([("page_id", "in", page_db_ids)])
    if columns:
        columns.unlink()


def _sync_list_page_columns(
    env: Environment,
    page: PageDefinition,
    page_db_id: int,
) -> None:
    """Upsert definition columns for a list page without resetting user layout.

    New declared fields are inserted visible, in declaration order. Existing
    rows keep ``sequence`` and ``is_hidden``. Declared fields removed from the
    page are deleted when they came from the definition. User-enabled columns
    stay. A user column later declared on the page is marked
    ``from_definition`` without changing its layout.
    """
    if page.type != "list":
        return

    Columns = env["core.page.list.column"]
    declared = _declared_list_field_names(page)
    declared_set = set(declared)

    by_name: dict[str, tuple[Any, dict[str, Any]]] = {}
    for record in Columns.search([("page_id", "=", page_db_id)]):
        rows = record.read(["field_name", "from_definition"])
        if not rows:
            continue
        field_name = rows[0].get("field_name")
        if isinstance(field_name, str) and field_name:
            by_name[field_name] = (record, rows[0])

    for index, field_name in enumerate(declared):
        found = by_name.get(field_name)
        if found is None:
            Columns.create(
                {
                    "page_id": page_db_id,
                    "field_name": field_name,
                    "is_hidden": False,
                    "sequence": index,
                    "from_definition": True,
                    # Addon models receive owner columns. Leave them empty so
                    # the shared list layout is not owned by the upgrade user.
                    "user_id": None,
                    "group_id": None,
                }
            )
            continue
        record, row = found
        if not row.get("from_definition"):
            record.write({"from_definition": True})

    for field_name, (record, row) in by_name.items():
        if field_name in declared_set:
            continue
        if row.get("from_definition"):
            record.unlink()


def sync_pages_and_menus(env: Environment, addon_names: list[str] | None = None) -> None:
    """Upsert ``core.page`` and ``core.menu.entry`` from loaded view registries.

    When *addon_names* is provided, stale pages and menu entries for those
    addons are removed if they no longer appear in the registries. Deleting a
    page also deletes its list-column rows. Each list page regenerates its
    definition columns after the page row is written.
    """
    CorePage = env["core.page"]
    CoreMenuEntry = env["core.menu.entry"]
    addon_filter = set(addon_names) if addon_names is not None else None

    model_names = {
        page.model for page in page_registry.items() if page.model is not None
    }
    model_ids: dict[str, int | None] = {
        model_name: _core_model_id_by_name(env, model_name)
        for model_name in model_names
    }

    synced_page_ids: set[str] = set()
    for page in page_registry.items():
        if addon_filter is not None and page.addon not in addon_filter:
            continue

        synced_page_ids.add(page.page_id)
        existing = CorePage.search([("page_id", "=", page.page_id)], limit=1)
        if existing:
            existing.write(_page_row_vals(page, model_ids=model_ids))
            page_db_id = existing.id
        else:
            created = CorePage.create(_page_row_vals(page, model_ids=model_ids))
            page_db_id = created.id
        _sync_list_page_columns(env, page, page_db_id)

    page_ids: dict[str, int | None] = {
        page.page_id: _core_page_id_by_page_id(env, page.page_id)
        for page in page_registry.items()
    }

    synced_menu_ids: set[str] = set()
    for entry in view_menu_registry.items():
        if addon_filter is not None and entry.addon not in addon_filter:
            continue

        synced_menu_ids.add(entry.entry_id)
        vals = _menu_row_vals(entry, page_ids=page_ids)
        existing = CoreMenuEntry.search([("entry_id", "=", entry.entry_id)], limit=1)
        if existing:
            existing.write(vals)
        else:
            CoreMenuEntry.create(vals)

    if addon_filter is None:
        return

    for menu_record in CoreMenuEntry.search([]):
        rows = menu_record.read(["entry_id", "addon"])
        row = rows[0]
        if row["addon"] not in addon_filter:
            continue
        if row["entry_id"] not in synced_menu_ids:
            menu_record.unlink()

    for page_record in CorePage.search([]):
        rows = page_record.read(["page_id", "addon"])
        row = rows[0]
        if row["addon"] not in addon_filter:
            continue
        if row["page_id"] not in synced_page_ids:
            _unlink_list_columns(env, [page_record.id])
            page_record.unlink()


def sync_metadata(env: Environment, addon_names: list[str]) -> None:
    """Sync models, fields, pages, and menus for *addon_names*."""
    global _syncing_metadata

    env = env.sudo()
    _syncing_metadata = True
    try:
        sync_models_and_fields(env, addon_names)
        sync_pages_and_menus(env, addon_names)
    finally:
        _syncing_metadata = False


def purge_addon_metadata(env: Environment, slug: str) -> None:
    """Remove synced pages, menus, models, and fields for an uninstalled addon."""
    env = env.sudo()
    CorePage = env["core.page"]
    CoreMenuEntry = env["core.menu.entry"]
    CoreModel = env["core.model"]
    CoreField = env["core.field"]

    for menu_record in CoreMenuEntry.search([("addon", "=", slug)]):
        menu_record.unlink()

    for page_record in CorePage.search([("addon", "=", slug)]):
        _unlink_list_columns(env, [page_record.id])
        page_record.unlink()

    module_id = _module_id_by_slug(env, slug)
    if module_id is None:
        return

    model_records = CoreModel.search([("module_id", "=", module_id)])
    if not model_records:
        return

    model_ids = [model_record.id for model_record in model_records]

    referencing_fields = CoreField.search([("related_model_id", "in", model_ids)])
    if referencing_fields:
        referencing_fields.write({"related_model_id": None})

    referencing_pages = CorePage.search([("model_id", "in", model_ids)])
    if referencing_pages:
        referencing_pages.write({"model_id": None})

    for model_record in model_records:
        fields = CoreField.search([("model_id", "=", model_record.id)])
        if fields:
            fields.unlink()
        model_record.unlink()


__all__ = [
    "is_syncing_metadata",
    "purge_addon_metadata",
    "sync_metadata",
    "sync_models_and_fields",
    "sync_pages_and_menus",
]
