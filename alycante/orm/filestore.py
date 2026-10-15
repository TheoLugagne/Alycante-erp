"""ORM helpers for ``filestore=`` fields persisted via a location column."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Iterable, Sequence

from alycante.exceptions import AlycanteError, ValidationError
from alycante.filestore import checksum, get_filestore

if TYPE_CHECKING:
    from alycante.orm.fields import Field
    from alycante.orm.models import Model, ModelRegistry, Recordset

_logger = logging.getLogger(__name__)

_NON_COLUMN_FIELD_TYPES = frozenset({"one2many", "many2many"})
_CONTENT_TYPE_FIELD = "content_type"

_FILESTORE_DOMAIN_OPERATORS = frozenset({"=", "!=", "in"})


def is_filestore_field(field: Any) -> bool:
    """Return whether *field* stores its payload in the filestore."""
    return bool(getattr(field, "filestore", None))


def is_filestore_location_field(model: type[Model], name: str) -> bool:
    """Return whether *name* is the location column targeted by a ``filestore=`` field."""
    return any(
        getattr(field, "filestore", None) == name for field in model._fields.values()
    )


def location_column_names(model: type[Model]) -> list[str]:
    """Return local (non-inherited) location column names for *model*."""
    names: list[str] = []
    seen: set[str] = set()
    for field in model._fields.values():
        if getattr(field, "inherited", False):
            continue
        loc = getattr(field, "filestore", None)
        if not loc or loc in seen:
            continue
        loc_field = model._fields.get(loc)
        if loc_field is None or getattr(loc_field, "inherited", False):
            continue
        seen.add(loc)
        names.append(loc)
    return names


def has_filestore_writes(model: type[Model], vals: dict[str, Any]) -> bool:
    """Return whether *vals* includes a local filestore logical field."""
    for name in vals:
        field = model._fields.get(name)
        if field is None:
            continue
        if getattr(field, "inherited", False):
            continue
        if is_filestore_field(field):
            return True
    return False


def encode_filestore_payload(
    field: Field,
    value: Any,
    *,
    validate: bool = False,
    record: Any = None,
) -> bytes | None:
    """Sanitize *value* and return UTF-8 bytes, or ``None`` for an empty body."""
    converted = field.convert(value)
    if validate:
        field.validate(converted, record=record)
    column = field.convert_to_column(converted)
    if column is None:
        return None
    text = str(column)
    if text == "":
        return None
    return text.encode("utf-8")


def location_for_payload(data: bytes) -> str:
    """Return the relative ``{ab}/{checksum}`` location for *data* without writing."""
    digest = checksum(data)
    return f"{digest[:2]}/{digest}"


def stored_filestore_location(location: Any) -> str | None:
    """Return the canonical relative path when *location* names an existing file."""
    if not isinstance(location, str) or not location.strip():
        return None
    store = get_filestore()
    try:
        path = store.resolve(location)
    except ValueError:
        return None
    if not path.is_file():
        return None
    return store.relative_path(path.name)


def explicit_filestore_locations(
    model: type[Model],
    vals: dict[str, Any],
    *,
    create: bool,
) -> dict[str, str]:
    """Accept a create-time location when no body field owns ``content_type``.

    Text, HTML, and Markdown keep the ``content_{type}`` path. Binary types
    such as PDF have no body field, so a caller may pass ``content_location``
    after :meth:`FileStore.put` when that path already points at the file.
    """
    if not create:
        return {}
    content_type = vals.get(_CONTENT_TYPE_FIELD)
    if not content_type:
        return {}

    updates: dict[str, str] = {}
    for location_name in location_column_names(model):
        if location_name not in vals:
            continue
        if _field_for_content_type(model, location_name, content_type) is not None:
            continue
        raw = vals.get(location_name)
        if raw in (None, ""):
            continue
        location = stored_filestore_location(raw)
        if location is None:
            raise ValidationError(
                f"{location_name} must point at a file in the filestore."
            )
        updates[location_name] = location
    return updates


def location_for_domain_value(field: Field, value: Any) -> str | None:
    """Hash a domain comparison value to a filestore location (no file write)."""
    payload = encode_filestore_payload(field, value, validate=False)
    if payload is None:
        return None
    return location_for_payload(payload)


def _pick_active_filestore_field(
    model: type[Model],
    location_name: str,
    vals: dict[str, Any],
    existing: dict[str, Any] | None,
) -> str | None:
    names = [
        name
        for name, field in model._fields.items()
        if getattr(field, "filestore", None) == location_name
        and not getattr(field, "inherited", False)
    ]
    if not names:
        return None

    content_type = None
    if _CONTENT_TYPE_FIELD in vals:
        content_type = vals.get(_CONTENT_TYPE_FIELD)
    elif existing is not None:
        content_type = existing.get(_CONTENT_TYPE_FIELD)

    if content_type:
        candidate = f"content_{content_type}"
        if candidate in names:
            return candidate
        type_name = str(content_type)
        for name in names:
            if model._fields[name]._type == type_name:
                return name

    in_vals = [name for name in names if name in vals]
    if len(in_vals) == 1:
        return in_vals[0]
    non_empty = [name for name in in_vals if vals[name] not in (None, "")]
    if len(non_empty) == 1:
        return non_empty[0]
    if len(names) == 1 and names[0] in vals:
        return names[0]
    return None


def persist_filestore_writes(
    model: type[Model],
    vals: dict[str, Any],
    *,
    existing: dict[str, Any] | None = None,
    record: Any = None,
) -> dict[str, str | None]:
    """Put filestore payloads from *vals* and return location-column assignments.

    Empty bodies map to ``NULL``. Returns an empty dict when *vals* does not
    include a payload for the active filestore field.
    """
    updates: dict[str, str | None] = {}
    for location_name in location_column_names(model):
        active = _pick_active_filestore_field(model, location_name, vals, existing)
        if active is None or active not in vals:
            continue
        field = model._fields[active]
        payload = encode_filestore_payload(
            field,
            vals[active],
            validate=True,
            record=record if record is not None and getattr(record, "_ids", None) else None,
        )
        if payload is None:
            updates[location_name] = None
            continue
        store = get_filestore()
        digest = store.put(payload)
        updates[location_name] = store.relative_path(digest)
    return updates


def fetch_filestore_context(
    cursor: Any,
    model: type[Model],
    ids: Sequence[int],
) -> list[dict[str, Any]]:
    """SELECT location columns (and ``content_type`` when local) for *ids*."""
    if not ids:
        return []
    table = model._table
    assert table is not None
    columns = ["id"]
    for name in location_column_names(model):
        if name not in columns:
            columns.append(name)
    content_type = model._fields.get(_CONTENT_TYPE_FIELD)
    if (
        content_type is not None
        and content_type.store
        and content_type._type not in _NON_COLUMN_FIELD_TYPES
        and not getattr(content_type, "inherited", False)
        and _CONTENT_TYPE_FIELD not in columns
    ):
        columns.append(_CONTENT_TYPE_FIELD)
    if len(columns) == 1:
        return []

    column_sql = ", ".join(f'"{column}"' for column in columns)
    placeholders = ", ".join("%s" for _ in ids)
    cursor.execute(
        f'SELECT {column_sql} FROM "{table}" WHERE id IN ({placeholders})',
        list(ids),
    )
    rows = cursor.fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["id"] = int(item["id"])
        result.append(item)
    return result


def collect_locations_from_rows(
    rows: Iterable[dict[str, Any]],
    location_names: Sequence[str],
) -> set[str]:
    """Return distinct non-empty location values from *rows*."""
    locations: set[str] = set()
    for row in rows:
        for name in location_names:
            value = row.get(name)
            if isinstance(value, str) and value:
                locations.add(value)
    return locations


def _registry_models(env: Any, model: type[Model]) -> list[type[Model]]:
    from alycante.orm.models import ModelRegistry

    registry = getattr(env, "registry", None)
    models: list[type[Model]] = []
    if isinstance(registry, ModelRegistry):
        models = list(registry)
    if model not in models:
        models.append(model)
    return models


def _location_table_columns(
    models: Iterable[type[Model]],
) -> list[tuple[str, str]]:
    seen: set[tuple[str, str]] = set()
    columns: list[tuple[str, str]] = []
    for model in models:
        table = getattr(model, "_table", None)
        if not table:
            continue
        for name in location_column_names(model):
            key = (table, name)
            if key in seen:
                continue
            seen.add(key)
            columns.append(key)
    return columns


def remaining_location_counts(env: Any, model: type[Model], locations: set[str]) -> dict[str, int]:
    """Count remaining row references to *locations* across the registry."""
    counts = {location: 0 for location in locations}
    if not locations:
        return counts

    loc_list = list(locations)
    placeholders = ", ".join("%s" for _ in loc_list)
    for table, column in _location_table_columns(_registry_models(env, model)):
        with env.cr.cursor() as cursor:
            cursor.execute(
                f'SELECT "{column}" AS loc, COUNT(*) AS n FROM "{table}" '
                f'WHERE "{column}" IN ({placeholders}) GROUP BY "{column}"',
                loc_list,
            )
            for row in cursor.fetchall():
                loc = row.get("loc") if isinstance(row, dict) else row[0]
                n = row.get("n") if isinstance(row, dict) else row[1]
                if loc in counts:
                    counts[loc] += int(n)
    return counts


def release_unreferenced_locations(
    env: Any,
    model: type[Model],
    locations: set[str],
) -> None:
    """Delete filestore files that are no longer referenced by any location column."""
    if not locations:
        return
    counts = remaining_location_counts(env, model, locations)
    store = get_filestore()
    for location, count in counts.items():
        if count:
            continue
        try:
            path = store.resolve(location)
        except ValueError:
            _logger.warning(
                "Skipping delete of invalid filestore location %s on %s",
                location,
                getattr(model, "_name", model),
            )
            continue
        store.delete(path.name)


def extra_filestore_select_columns(
    model: type[Model],
    field_names: Sequence[str],
) -> list[str]:
    """Return extra SQL columns needed to hydrate requested filestore fields."""
    requested = [
        name
        for name in field_names
        if (field := model._fields.get(name)) is not None and is_filestore_field(field)
    ]
    if not requested:
        return []

    extra: list[str] = []
    locations: set[str] = set()
    for name in requested:
        field = model._fields[name]
        if getattr(field, "inherited", False):
            continue
        loc = field.filestore
        if loc and loc in model._fields and loc not in locations:
            loc_field = model._fields[loc]
            if not getattr(loc_field, "inherited", False) and loc_field.store:
                locations.add(loc)
                extra.append(loc)

    if not extra:
        return []

    content_type = model._fields.get(_CONTENT_TYPE_FIELD)
    if (
        content_type is not None
        and content_type.store
        and content_type._type not in _NON_COLUMN_FIELD_TYPES
        and not getattr(content_type, "inherited", False)
        and _CONTENT_TYPE_FIELD not in extra
    ):
        extra.append(_CONTENT_TYPE_FIELD)
    return extra


def _field_for_content_type(
    model: type[Model],
    location_name: str,
    content_type: Any,
) -> str | None:
    names = [
        name
        for name, field in model._fields.items()
        if getattr(field, "filestore", None) == location_name
        and not getattr(field, "inherited", False)
    ]
    if not names:
        return None
    if content_type:
        candidate = f"content_{content_type}"
        if candidate in names:
            return candidate
        type_name = str(content_type)
        for name in names:
            if model._fields[name]._type == type_name:
                return name
    if len(names) == 1:
        return names[0]
    return None


def _load_location_bytes(location: str, *, model_name: str, record_id: int) -> str:
    try:
        store = get_filestore()
        path = store.resolve(location)
    except ValueError:
        _logger.warning(
            "Invalid filestore location %s for %s id=%s",
            location,
            model_name,
            record_id,
        )
        return ""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        _logger.warning(
            "Missing filestore file for %s id=%s location=%s",
            model_name,
            record_id,
            location,
        )
        return ""
    return data.decode("utf-8")


def hydrate_filestore_rows(
    model: type[Model],
    rows: list[dict[str, Any]],
    raw_rows: Sequence[Any],
    field_names: Sequence[str],
    recordset: Recordset | None = None,
) -> None:
    """Fill requested filestore fields on *rows* from location columns in *raw_rows*."""
    requested = [
        name
        for name in field_names
        if (field := model._fields.get(name)) is not None
        and is_filestore_field(field)
        and not getattr(field, "inherited", False)
    ]
    if not requested or not rows:
        return

    model_name = model._name or ""
    raw_by_id: dict[int, Any] = {}
    for raw in raw_rows:
        raw_by_id[int(raw["id"])] = raw

    location_names = location_column_names(model)

    for item in rows:
        record_id = int(item["id"])
        raw = raw_by_id.get(record_id, {})
        content_type = None
        if _CONTENT_TYPE_FIELD in raw:
            content_type = raw.get(_CONTENT_TYPE_FIELD)
        elif _CONTENT_TYPE_FIELD in item:
            content_type = item.get(_CONTENT_TYPE_FIELD)

        for location_name in location_names:
            location = raw.get(location_name) if raw else None
            active = _field_for_content_type(model, location_name, content_type)
            siblings = [
                name
                for name, field in model._fields.items()
                if getattr(field, "filestore", None) == location_name
                and not getattr(field, "inherited", False)
            ]
            body: str | None
            if active is None:
                # No ``content_{type}`` field (PDF and other binary types).
                # Leave the text bodies empty and do not decode the file.
                body = None
            elif not location:
                body = ""
            else:
                body = _load_location_bytes(
                    str(location),
                    model_name=model_name,
                    record_id=record_id,
                )

            for name in siblings:
                if name not in requested:
                    continue
                field = model._fields[name]
                if name == active:
                    value = field.convert_to_record(body)
                else:
                    value = None
                item[name] = value
                if recordset is not None:
                    recordset._cache_set(record_id, name, value)


def compile_filestore_domain_leaf(
    field: Field,
    field_name: str,
    operator: str,
    value: Any,
    column_sql: str,
) -> tuple[str, list[Any]]:
    """Compile a domain leaf against a filestore field into SQL on the location column."""
    if operator not in _FILESTORE_DOMAIN_OPERATORS:
        raise ValidationError(
            f"Unsupported domain operator {operator!r} on filestore field {field_name!r}."
        )

    if operator == "in":
        if not isinstance(value, (list, tuple, set)):
            raise ValidationError(
                f"Operator 'in' requires a sequence, got {type(value).__name__}."
            )
        values = list(value)
        if not values:
            return "FALSE", []
        locations = [location_for_domain_value(field, item) for item in values]
        nulls = [loc for loc in locations if loc is None]
        concretes = [loc for loc in locations if loc is not None]
        clauses: list[str] = []
        params: list[Any] = []
        if concretes:
            placeholders = ", ".join("%s" for _ in concretes)
            clauses.append(f"{column_sql} IN ({placeholders})")
            params.extend(concretes)
        if nulls:
            clauses.append(f"{column_sql} IS NULL")
        if not clauses:
            return "FALSE", []
        if len(clauses) == 1:
            return clauses[0], params
        return f"({' OR '.join(clauses)})", params

    location = location_for_domain_value(field, value)
    if operator == "=":
        if location is None:
            return f"{column_sql} IS NULL", []
        return f"{column_sql} = %s", [location]
    if location is None:
        return f"{column_sql} IS NOT NULL", []
    return f"{column_sql} != %s", [location]


def validate_filestore_fields(registry: ModelRegistry) -> None:
    """Ensure ``filestore=`` targets a stored scalar column on the same model."""
    for model in registry:
        for name, field in model._fields.items():
            loc = getattr(field, "filestore", None)
            if not loc:
                continue
            if getattr(field, "inherited", False):
                continue
            loc_field = model._fields.get(loc)
            if loc_field is None:
                raise AlycanteError(
                    f"Field {model._name!r}.{name!r} filestore={loc!r} does not "
                    f"refer to a field on the same model."
                )
            if getattr(loc_field, "filestore", None):
                raise AlycanteError(
                    f"Field {model._name!r}.{name!r} filestore={loc!r} cannot "
                    f"target another filestore field."
                )
            if not loc_field.store or loc_field._type in _NON_COLUMN_FIELD_TYPES:
                raise AlycanteError(
                    f"Field {model._name!r}.{name!r} filestore={loc!r} must "
                    f"target a stored scalar column."
                )


def _logical_filestore_field_names(model: type[Model], location_name: str) -> list[str]:
    return [
        name
        for name, field in model._fields.items()
        if getattr(field, "filestore", None) == location_name
        and not getattr(field, "inherited", False)
    ]


def _existing_table_columns(cursor: Any, table: str) -> set[str]:
    cursor.execute(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        """,
        (table,),
    )
    return {row["column_name"] for row in cursor.fetchall()}


def _migrate_model_legacy_filestore_columns(model: type[Model], cr: Any) -> None:
    """Copy leftover TEXT bodies into the filestore, then DROP those columns."""
    if not getattr(model, "_auto", True):
        return
    table = model._table
    if not table:
        return

    location_names = location_column_names(model)
    if not location_names:
        return

    from alycante.orm.tables import _quote_ident

    quoted_table = _quote_ident(table)
    with cr.cursor() as cursor:
        existing = _existing_table_columns(cursor, table)
        if not existing:
            return

        store = None
        dropped: list[str] = []
        migrated = 0
        for location_name in location_names:
            if location_name not in existing:
                _logger.warning(
                    "Skipping filestore migration on %s: location column %s is missing",
                    model._name,
                    location_name,
                )
                continue
            logical = _logical_filestore_field_names(model, location_name)
            legacy = [name for name in logical if name in existing]
            if not legacy:
                continue

            select_columns = ["id", location_name, *legacy]
            has_content_type = (
                _CONTENT_TYPE_FIELD in existing and _CONTENT_TYPE_FIELD in model._fields
            )
            if has_content_type and _CONTENT_TYPE_FIELD not in select_columns:
                select_columns.append(_CONTENT_TYPE_FIELD)

            column_sql = ", ".join(_quote_ident(name) for name in select_columns)
            quoted_location = _quote_ident(location_name)
            cursor.execute(
                f"SELECT {column_sql} FROM {quoted_table} "
                f"WHERE {quoted_location} IS NULL OR {quoted_location} = ''"
            )
            rows = cursor.fetchall()
            for row in rows:
                record_id = int(row["id"])
                content_type = row.get(_CONTENT_TYPE_FIELD) if has_content_type else None
                active = _field_for_content_type(model, location_name, content_type)
                if active is None or active not in legacy:
                    _logger.warning(
                        "Skipping filestore migration for %s id=%s: no TEXT column "
                        "for content_type=%r",
                        model._name,
                        record_id,
                        content_type,
                    )
                    continue
                payload = encode_filestore_payload(
                    model._fields[active],
                    row.get(active),
                    validate=False,
                )
                if payload is None:
                    continue
                if store is None:
                    store = get_filestore()
                digest = store.put(payload)
                cursor.execute(
                    f"UPDATE {quoted_table} SET {quoted_location} = %s WHERE id = %s",
                    (store.relative_path(digest), record_id),
                )
                migrated += 1

            drop_sql = ", ".join(
                f"DROP COLUMN IF EXISTS {_quote_ident(name)}" for name in legacy
            )
            cursor.execute(f"ALTER TABLE {quoted_table} {drop_sql}")
            dropped.extend(legacy)

        if dropped:
            _logger.info(
                "Migrated %s filestore row(s) on %s and dropped columns %s",
                migrated,
                model._name,
                dropped,
            )


def migrate_legacy_filestore_columns(registry: ModelRegistry, cr: Any) -> None:
    """Move leftover TEXT columns of ``filestore=`` fields into the filestore.

    After :func:`~alycante.orm.tables.sync_registry` has added location columns,
    any still-present logical columns (``content_html`` / ``content_markdown`` /
    ``content_text`` historically) are copied from the active ``content_type``
    into the filestore, ``content_location`` is updated, and the TEXT columns
    are dropped. New installs never create those columns, so this is a no-op.
    """
    for model in registry:
        _migrate_model_legacy_filestore_columns(model, cr)


__all__ = [
    "collect_locations_from_rows",
    "compile_filestore_domain_leaf",
    "encode_filestore_payload",
    "explicit_filestore_locations",
    "extra_filestore_select_columns",
    "fetch_filestore_context",
    "has_filestore_writes",
    "hydrate_filestore_rows",
    "is_filestore_field",
    "is_filestore_location_field",
    "location_column_names",
    "location_for_domain_value",
    "location_for_payload",
    "migrate_legacy_filestore_columns",
    "persist_filestore_writes",
    "release_unreferenced_locations",
    "remaining_location_counts",
    "stored_filestore_location",
    "validate_filestore_fields",
]
