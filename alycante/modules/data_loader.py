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


def load_manifest_data_file(
    env: Environment,
    addon_slug: str,
    data_path: str,
    *,
    upgrade: bool = False,
) -> None:
    """Load one manifest ``data`` file and create records for each model block.

    When ``upgrade`` is true, blocks marked ``noupdate: true`` are skipped so
    seed data is not duplicated on module upgrade.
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

    for model_name, records, noupdate in _parse_data_document(
        addon_slug, resolved, raw
    ):
        if upgrade and noupdate:
            continue
        if model_name not in env.registry:
            raise AlycanteError(
                f"Addon {addon_slug!r} data file {data_path!r} references "
                f"unknown model {model_name!r}."
            )
        Model = env[model_name]
        for record in records:
            Model.create(record)


__all__ = ["load_manifest_data_file"]
