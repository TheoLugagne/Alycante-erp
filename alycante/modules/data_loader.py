"""Load manifest-declared YAML data files during module installation."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from alycante.exceptions import AlycanteError
from alycante.modules.registry import get_addon_root

if TYPE_CHECKING:
    from alycante.orm.environments import Environment


def _resolve_data_file(addon_slug: str, data_path: str) -> Path:
    path = Path(data_path)
    if path.is_absolute():
        raise AlycanteError(
            f"Addon {addon_slug!r} data path must be relative to the addon root: {data_path!r}."
        )
    addon_root = get_addon_root(addon_slug).resolve()
    resolved = (addon_root / path).resolve()
    try:
        resolved.relative_to(addon_root)
    except ValueError as exc:
        raise AlycanteError(
            f"Addon {addon_slug!r} data path escapes addon root: {data_path!r}."
        ) from exc
    return resolved


def _parse_data_document(
    addon_slug: str,
    data_path: Path,
    raw: Any,
) -> list[tuple[str, list[dict[str, Any]], bool]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise AlycanteError(
            f"{data_path} must contain a YAML list of model blocks "
            f"(got {type(raw).__name__})."
        )

    blocks: list[tuple[str, list[dict[str, Any]], bool]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise AlycanteError(
                f"{data_path} entry {index} must be a mapping with 'model' and 'records'."
            )
        model_name = item.get("model")
        if not isinstance(model_name, str) or not model_name.strip():
            raise AlycanteError(
                f"{data_path} entry {index} must define a non-empty string 'model'."
            )
        noupdate = item.get("noupdate", False)
        if not isinstance(noupdate, bool):
            raise AlycanteError(
                f"{data_path} entry {index} 'noupdate' must be a boolean when set."
            )
        records = item.get("records")
        if records is None:
            records = []
        if not isinstance(records, list):
            raise AlycanteError(
                f"{data_path} entry {index} 'records' must be a list."
            )
        parsed_records: list[dict[str, Any]] = []
        for record_index, record in enumerate(records):
            if not isinstance(record, dict):
                raise AlycanteError(
                    f"{data_path} model {model_name!r} record {record_index} "
                    f"must be a mapping."
                )
            parsed_records.append(record)
        blocks.append((model_name.strip(), parsed_records, noupdate))
    return blocks


def _seed_yaml_ref(model_name: str, record: dict[str, Any]) -> str | None:
    explicit = record.get("yaml_ref")
    if explicit is not None:
        if not isinstance(explicit, str) or not explicit.strip():
            raise AlycanteError(
                "Seed data yaml_ref must be a non-empty string when set."
            )
        return explicit.strip()

    xml_id = record.get("id")
    if isinstance(xml_id, str) and xml_id.strip():
        return f"{model_name}_{xml_id.strip()}"
    return None


def _lookup_yaml_ref_in_db(
    env: Environment,
    ref: str,
    external_ids: dict[str, int],
) -> int | None:
    if "." not in ref:
        return None
    for model_name, _model_cls in env.registry.items():
        found = env[model_name].search([("yaml_ref", "=", ref)], limit=1)
        if found:
            record_id = int(found.id)
            external_ids[ref] = record_id
            return record_id
    return None


def _resolve_seed_value(
    value: Any,
    env: Environment,
    external_ids: dict[str, int],
) -> Any:
    if isinstance(value, dict):
        if set(value.keys()) == {"ref"}:
            ref = value.get("ref")
            if not isinstance(ref, str) or not ref.strip():
                raise AlycanteError("Seed data ref must be a non-empty string.")
            ref = ref.strip()
            resolved = external_ids.get(ref)
            if resolved is None:
                resolved = _lookup_yaml_ref_in_db(env, ref, external_ids)
            if resolved is None:
                raise AlycanteError(f"Unknown seed data ref {ref!r}.")
            return resolved
        return {
            key: _resolve_seed_value(item, env, external_ids)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [
            _resolve_seed_value(item, env, external_ids) for item in value
        ]
    return value


def _resolve_seed_record(
    record: dict[str, Any],
    env: Environment,
    external_ids: dict[str, int],
) -> tuple[str | None, dict[str, Any]]:
    xml_id = record.get("id")
    if xml_id is not None and (not isinstance(xml_id, str) or not xml_id.strip()):
        raise AlycanteError("Seed data record id must be a non-empty string when set.")

    vals = {
        key: _resolve_seed_value(value, env, external_ids)
        for key, value in record.items()
        if key not in ("id", "yaml_ref")
    }
    return (xml_id.strip() if isinstance(xml_id, str) else None, vals)


def load_manifest_data_file(
    env: Environment,
    addon_slug: str,
    data_path: str,
    *,
    upgrade: bool = False,
) -> None:
    """Load one manifest ``data`` file and create records for each model block.

    When ``upgrade`` is true, existing ``noupdate`` records (matched by
    ``yaml_ref``) are left unchanged, but missing records are still created.
    """
    resolved = _resolve_data_file(addon_slug, data_path)
    if not resolved.is_file():
        raise AlycanteError(
            f"Addon {addon_slug!r} manifest data file not found: {resolved}."
        )

    try:
        raw = yaml.safe_load(resolved.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise AlycanteError(f"Invalid YAML in {resolved}: {exc}") from exc

    external_ids: dict[str, int] = {}
    env = env.sudo()
    for model_name, records, noupdate in _parse_data_document(
        addon_slug, resolved, raw
    ):
        if model_name not in env.registry:
            raise AlycanteError(
                f"Addon {addon_slug!r} data file {data_path!r} references "
                f"unknown model {model_name!r}."
            )
        Model = env[model_name]
        for record in records:
            yaml_ref = _seed_yaml_ref(model_name, record)
            xml_id, vals = _resolve_seed_record(record, env, external_ids)
            if yaml_ref is not None:
                existing = Model.search([("yaml_ref", "=", yaml_ref)], limit=1)
                if existing:
                    if upgrade and noupdate:
                        if xml_id is not None:
                            if xml_id in external_ids:
                                raise AlycanteError(f"Duplicate seed data id {xml_id!r}.")
                            external_ids[xml_id] = int(existing.id)
                        external_ids[yaml_ref] = int(existing.id)
                        continue
                    raise AlycanteError(
                        f"Seed data yaml_ref {yaml_ref!r} already exists "
                        f"on {model_name!r}."
                    )
                vals["yaml_ref"] = yaml_ref
            elif upgrade and noupdate:
                continue
            created = Model.create(vals)
            if xml_id is not None:
                if xml_id in external_ids:
                    raise AlycanteError(f"Duplicate seed data id {xml_id!r}.")
                external_ids[xml_id] = int(created.id)
            if yaml_ref is not None:
                external_ids[yaml_ref] = int(created.id)


__all__ = ["load_manifest_data_file"]
