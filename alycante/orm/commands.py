"""CRUD command implementations for :class:`~alycante.orm.models.Recordset`."""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Iterable, Sequence

from alycante.orm.domains import build_domain_query, parse_order
from alycante.orm.filestore import (
    collect_locations_from_rows,
    explicit_filestore_locations,
    extra_filestore_select_columns,
    fetch_filestore_context,
    has_filestore_writes,
    hydrate_filestore_rows,
    is_filestore_field,
    is_filestore_location_field,
    location_column_names,
    persist_filestore_writes,
    release_unreferenced_locations,
)

if TYPE_CHECKING:
    from collections.abc import Collection

    from alycante.orm.models import Model, Recordset
    from .types import ValuesType

    CommandValue = tuple[Command, int, ValuesType | Collection[int]]

_NON_COLUMN_FIELD_TYPES = frozenset({"one2many", "many2many"})


class Command(enum.IntEnum):
    CREATE = 1
    UPDATE = 2
    DELETE = 3
    UNLINK = 4
    LINK = 5
    CLEAR = 6
    SET = 7

    @classmethod
    def create(cls, values: ValuesType) -> CommandValue:
        return cls.CREATE, 0, values

    @classmethod
    def update(cls, values: ValuesType) -> CommandValue:
        return cls.UPDATE, 0, values

    @classmethod
    def delete(cls, ids: Collection[int]) -> CommandValue:
        return cls.DELETE, 0, ids

    @classmethod
    def unlink(cls, ids: Collection[int]) -> CommandValue:
        return cls.UNLINK, 0, ids

    @classmethod
    def link(cls, ids: Collection[int]) -> CommandValue:
        return cls.LINK, 0, ids

    @classmethod
    def clear(cls) -> CommandValue:
        return cls.CLEAR, 0, ()

    @classmethod
    def set(cls, values: ValuesType) -> CommandValue:
        return cls.SET, 0, values


def _is_local_column_field(field: Any) -> bool:
    return bool(
        field.store
        and field._type not in _NON_COLUMN_FIELD_TYPES
        and not getattr(field, "inherited", False)
    )


def _inherits_map(model: type[Model]) -> dict[str, str]:
    inherits = getattr(model, "_inherits_map", None)
    return dict(inherits) if inherits else {}


def _split_values(
    model: type[Model],
    vals: dict[str, Any],
    *,
    create: bool = False,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
    """Split *vals* into local columns, delegated values, and x2many writes."""
    local: dict[str, Any] = {}
    delegated: dict[str, dict[str, Any]] = {}
    x2many: dict[str, Any] = {}
    for name, value in vals.items():
        field = model._fields.get(name)
        if field is None:
            continue
        if getattr(field, "inherited", False):
            parent_name = field.inherited_from
            if parent_name:
                delegated.setdefault(parent_name, {})[name] = value
            continue
        if field._type in _NON_COLUMN_FIELD_TYPES:
            if field.store and not field.readonly:
                x2many[name] = value
            continue
        if is_filestore_location_field(model, name):
            continue
        if not field.store:
            continue
        if field.readonly and not create:
            continue
        local[name] = value
    return local, delegated, x2many


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _stored_field_names(recordset: Recordset) -> list[str]:
    return [
        name
        for name, field in recordset._model._fields.items()
        if name != "id" and _is_local_column_field(field)
    ]


def _is_computed_field(field: Any) -> bool:
    return bool(getattr(field, "compute", None))


def _is_non_stored_computed_field(field: Any) -> bool:
    return _is_computed_field(field) and not field.store


def _all_readable_field_names(recordset: Recordset) -> list[str]:
    return [
        name
        for name, field in recordset._model._fields.items()
        if name != "id"
        and (field.store or _is_computed_field(field) or is_filestore_field(field))
    ]


def _resolve_read_field_names(
    model: type[Model],
    fields: Sequence[str],
) -> list[str]:
    from alycante.http.metadata import resolve_model_read_fields

    requested = [name for name in fields if name != "id"]
    resolved = resolve_model_read_fields(model, requested)
    x2many = [
        name
        for name in requested
        if name not in resolved
        and (field := model._fields.get(name)) is not None
        and field.store
        and field._type in _NON_COLUMN_FIELD_TYPES
    ]
    non_stored_computed = [
        name
        for name in requested
        if name not in resolved
        and (field := model._fields.get(name)) is not None
        and _is_non_stored_computed_field(field)
    ]
    filestore_fields = [
        name
        for name in requested
        if name not in resolved
        and (field := model._fields.get(name)) is not None
        and is_filestore_field(field)
    ]
    return [*resolved, *x2many, *non_stored_computed, *filestore_fields]


def _invoke_hooks(
    model: type[Model],
    hook_name: str,
    *args: Any,
    **kwargs: Any,
) -> None:
    """Invoke a lifecycle hook on *model* (base then extensions when chained)."""
    hook = getattr(model, hook_name, None)
    if hook is not None:
        hook(*args, **kwargs)


def _recompute_stored_after_write(
    recordset: Recordset,
    written_field_names: set[str],
) -> None:
    """Recompute and persist stored computed fields triggered by a write."""
    from alycante.orm.compute import recompute_and_persist, triggered_computed_fields

    triggered = triggered_computed_fields(recordset._model, written_field_names)
    if triggered:
        recompute_and_persist(recordset, triggered)


def _recompute_remote_after_comodel_write(
    recordset: Recordset,
    written_field_names: set[str],
) -> None:
    """Recompute owner-model stored computed fields after a comodel write."""
    from alycante.orm.compute import recompute_remote_triggers

    recompute_remote_triggers(recordset, written_field_names)


def _prepare_values(
    recordset: Recordset,
    vals: dict[str, Any],
    *,
    create: bool = False,
) -> dict[str, Any]:
    model = recordset._model
    values = dict(vals)
    if create:
        for name, field in model._fields.items():
            if name == "id" or name in values:
                continue
            if not _is_local_column_field(field):
                continue
            if field.readonly:
                continue
            default = field.get_default()
            if default is not None:
                values[name] = default

    prepared: dict[str, Any] = {}
    for name, value in values.items():
        field = model._fields.get(name)
        if field is None or not _is_local_column_field(field):
            continue
        if is_filestore_location_field(model, name):
            continue
        if field.readonly and not create:
            continue
        converted = field.convert(value)
        if getattr(field, "password", False) and (
            converted is None or converted == ""
        ):
            continue
        field.validate(converted, record=recordset if recordset._ids else None)
        prepared[name] = field.convert_to_column(converted)
    return prepared


def _prepare_parent_values(
    env: Any,
    parent_model: type[Model],
    vals: dict[str, Any],
    *,
    create: bool = False,
) -> dict[str, Any]:
    from alycante.orm.models import Recordset as RecordsetCls

    parent_recordset = RecordsetCls(env, parent_model)
    return _prepare_values(parent_recordset, vals, create=create)


def _is_command_value(value: Any) -> bool:
    if not isinstance(value, tuple) or len(value) != 3:
        return False
    cmd, record_id, _payload = value
    if not isinstance(record_id, int):
        return False
    if isinstance(cmd, Command):
        return True
    return isinstance(cmd, int) and cmd in Command._value2member_map_


def _coerce_ids(value: Any) -> list[int]:
    if value is None:
        return []
    if isinstance(value, int):
        return [value]
    if isinstance(value, (list, tuple, set)):
        if not value:
            return []
        if _is_command_value(value):
            return _coerce_ids(value[2] if len(value) > 2 else ())
        return [int(item) for item in value]
    return [int(value)]


def _parse_single_x2many_command(value: tuple[Any, ...]) -> tuple[Command, list[int]]:
    cmd = value[0]
    if not isinstance(cmd, Command):
        cmd = Command(int(cmd))
    payload = value[2] if len(value) > 2 else ()
    if cmd is Command.CLEAR:
        return cmd, []
    return cmd, _coerce_ids(payload)


def _parse_x2many_write_value(value: Any) -> list[tuple[Command, list[int]]]:
    if value is None or value == "":
        return []

    if _is_command_value(value):
        return [_parse_single_x2many_command(tuple(value))]

    if isinstance(value, (list, tuple)):
        if not value:
            return [(Command.SET, [])]
        if isinstance(value[0], tuple) and _is_command_value(value[0]):
            return [_parse_single_x2many_command(tuple(item)) for item in value]
        return [(Command.SET, _coerce_ids(value))]

    raise ValueError(f"Unsupported x2many write value: {value!r}.")


def _fetch_one2many_linked_ids(
    cursor: Any,
    comodel_table: str,
    inverse: str,
    parent_id: int,
) -> set[int]:
    cursor.execute(
        f'SELECT id FROM "{comodel_table}" WHERE "{inverse}" = %s',
        [parent_id],
    )
    return {int(row["id"]) for row in cursor.fetchall()}


def _fetch_many2many_linked_ids(
    cursor: Any,
    spec: Any,
    parent_id: int,
) -> set[int]:
    cursor.execute(
        f'SELECT "{spec.column2}" FROM "{spec.table}" WHERE "{spec.column1}" = %s',
        [parent_id],
    )
    return {int(row[spec.column2]) for row in cursor.fetchall()}


def _resolve_x2many_target_ids(
    current_ids: set[int],
    commands: list[tuple[Command, list[int]]],
) -> set[int]:
    linked = set(current_ids)
    for cmd, ids in commands:
        if cmd is Command.SET:
            linked = set(ids)
        elif cmd is Command.LINK:
            linked.update(ids)
        elif cmd is Command.UNLINK:
            linked.difference_update(ids)
        elif cmd is Command.CLEAR:
            linked.clear()
        else:
            raise ValueError(
                f"Unsupported x2many command {cmd!r}; "
                "expected SET, LINK, UNLINK, or CLEAR."
            )
    return linked


def _inverse_unlink_deletes_comodel(comodel: type[Model], inverse: str) -> bool:
    inverse_field = comodel._fields.get(inverse)
    return (
        inverse_field is not None
        and inverse_field._type == "many2one"
        and getattr(inverse_field, "required", False)
    )


def _write_one2many_links(
    cursor: Any,
    env: Any,
    model: type[Model],
    parent_id: int,
    field: Any,
    target_ids: set[int],
) -> None:
    related_model = _related_model_name(field)
    if related_model is None:
        return

    comodel = env.registry[related_model]
    comodel_table = comodel._table
    if comodel_table is None:
        return

    inverse = field.inverse
    current_ids = _fetch_one2many_linked_ids(
        cursor,
        comodel_table,
        inverse,
        parent_id,
    )
    to_unlink = current_ids - target_ids
    to_link = target_ids - current_ids

    if to_unlink:
        placeholders = ", ".join("%s" for _ in to_unlink)
        if _inverse_unlink_deletes_comodel(comodel, inverse):
            cursor.execute(
                f'DELETE FROM "{comodel_table}" '
                f'WHERE "{inverse}" = %s AND id IN ({placeholders})',
                [parent_id, *to_unlink],
            )
        else:
            cursor.execute(
                f'UPDATE "{comodel_table}" SET "{inverse}" = NULL '
                f'WHERE "{inverse}" = %s AND id IN ({placeholders})',
                [parent_id, *to_unlink],
            )
    if to_link:
        placeholders = ", ".join("%s" for _ in to_link)
        cursor.execute(
            f'UPDATE "{comodel_table}" SET "{inverse}" = %s '
            f"WHERE id IN ({placeholders})",
            [parent_id, *to_link],
        )


def _check_one2many_link_access(
    env: Any,
    model: type[Model],
    parent_ids: Sequence[int],
    x2many_vals: dict[str, Any],
) -> None:
    """Require write access on the records a one2many write would attach.

    Linking updates the inverse column of the target with raw SQL. For models
    whose access depends on their parent (``_record_access_domain``), an
    unchecked link would let a user pull someone else's record into their scope.
    """
    from alycante.orm.access import check_record_operation
    from alycante.orm.models import Recordset as RecordsetCls

    for field_name, raw_value in x2many_vals.items():
        field = model._fields.get(field_name)
        if field is None or field._type != "one2many":
            continue
        related_model = _related_model_name(field)
        if related_model is None or related_model not in env.registry:
            continue
        comodel = env.registry[related_model]
        if not callable(getattr(comodel, "_record_access_domain", None)):
            continue

        requested = _resolve_x2many_target_ids(
            set(), _parse_x2many_write_value(raw_value)
        )
        if not requested:
            continue
        for parent_id in parent_ids or (None,):
            linked: set[int] = set()
            if parent_id is not None:
                with env.cr.cursor() as cursor:
                    linked = _fetch_one2many_linked_ids(
                        cursor, comodel._table, field.inverse, int(parent_id)
                    )
            added = sorted(requested - linked)
            if added:
                check_record_operation(
                    RecordsetCls(env, comodel, added), "write", vals={}
                )


def _write_many2many_links(
    cursor: Any,
    model: type[Model],
    parent_id: int,
    field: Any,
    target_ids: set[int],
) -> None:
    from alycante.orm.fields_relational import relation_table_spec

    spec = relation_table_spec(field, model)
    current_ids = _fetch_many2many_linked_ids(cursor, spec, parent_id)
    to_unlink = current_ids - target_ids
    to_link = target_ids - current_ids

    if to_unlink:
        placeholders = ", ".join("%s" for _ in to_unlink)
        cursor.execute(
            f'DELETE FROM "{spec.table}" '
            f'WHERE "{spec.column1}" = %s AND "{spec.column2}" IN ({placeholders})',
            [parent_id, *to_unlink],
        )
    for comodel_id in sorted(to_link):
        cursor.execute(
            f'INSERT INTO "{spec.table}" ("{spec.column1}", "{spec.column2}") '
            f"VALUES (%s, %s)",
            [parent_id, comodel_id],
        )


def _apply_x2many_writes(
    cursor: Any,
    env: Any,
    model: type[Model],
    parent_ids: Sequence[int],
    x2many_vals: dict[str, Any],
    *,
    create: bool = False,
) -> dict[int, dict[str, list[int]]]:
    resolved: dict[int, dict[str, list[int]]] = {
        int(parent_id): {} for parent_id in parent_ids
    }
    if not x2many_vals or not parent_ids:
        return resolved

    from alycante.orm.access import filter_readable_ids

    for field_name, raw_value in x2many_vals.items():
        field = model._fields.get(field_name)
        if field is None or field._type not in _NON_COLUMN_FIELD_TYPES:
            continue

        commands = _parse_x2many_write_value(raw_value)

        for parent_id in parent_ids:
            parent_id = int(parent_id)
            if create and not commands:
                target_ids: set[int] = set()
            elif create:
                target_ids = _resolve_x2many_target_ids(set(), commands)
            else:
                if field._type == "one2many":
                    related_model = _related_model_name(field)
                    if related_model is None:
                        continue
                    comodel = env.registry[related_model]
                    comodel_table = comodel._table
                    if comodel_table is None:
                        continue
                    current_ids = _fetch_one2many_linked_ids(
                        cursor,
                        comodel_table,
                        field.inverse,
                        parent_id,
                    )
                else:
                    from alycante.orm.fields_relational import relation_table_spec

                    spec = relation_table_spec(field, model)
                    current_ids = _fetch_many2many_linked_ids(cursor, spec, parent_id)
                target_ids = _resolve_x2many_target_ids(current_ids, commands)
                if field._type == "one2many":
                    # The user never saw these rows, so SET must not detach them.
                    removed = current_ids - target_ids
                    target_ids |= removed - set(
                        filter_readable_ids(env, comodel, removed)
                    )

            if field._type == "one2many":
                _write_one2many_links(
                    cursor,
                    env,
                    model,
                    parent_id,
                    field,
                    target_ids,
                )
            else:
                _write_many2many_links(
                    cursor,
                    model,
                    parent_id,
                    field,
                    target_ids,
                )
            resolved[parent_id][field_name] = sorted(target_ids)

    return resolved


def _cache_vals_with_x2many(
    vals: dict[str, Any],
    x2many_resolved: dict[str, list[int]],
) -> dict[str, Any]:
    cache_vals = dict(vals)
    cache_vals.update(x2many_resolved)
    return cache_vals


def create(
    recordset: Recordset,
    vals_list: dict[str, Any] | Sequence[dict[str, Any]],
) -> Recordset:
    if recordset._ids:
        raise ValueError("create() must be called on an empty recordset.")

    if isinstance(vals_list, dict):
        vals_list = [vals_list]

    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    from alycante.orm.access import (
        apply_create_defaults,
        check_record_operation,
        resolve_create_user_id,
        validate_owner_assignment,
    )

    normalized: list[dict[str, Any]] = []
    for vals in vals_list:
        item = dict(vals)
        apply_create_defaults(env, model, item)
        validate_owner_assignment(env, model, item)
        check_record_operation(recordset, "create", vals=item)
        _check_one2many_link_access(env, model, (), item)
        normalized.append(item)
    if not normalized:
        check_record_operation(recordset, "create")
    vals_list = normalized

    created_ids: list[int] = []
    now = _utcnow()
    uid = env.uid

    with env.cr.cursor() as cursor:
        for vals in vals_list:
            local_vals, delegated_vals, x2many_vals = _split_values(model, vals, create=True)
            inherits = _inherits_map(model)

            for parent_name, parent_field_vals in delegated_vals.items():
                fk_field = inherits.get(parent_name)
                if fk_field is None:
                    continue
                if fk_field in local_vals and local_vals[fk_field]:
                    continue

                parent_model = env.registry[parent_name]
                parent_prepared = _prepare_parent_values(
                    env,
                    parent_model,
                    parent_field_vals,
                    create=True,
                )
                parent_prepared.update(
                    persist_filestore_writes(
                        parent_model,
                        parent_field_vals,
                        existing=None,
                        record=None,
                    )
                )
                if "user_id" in parent_model._fields:
                    parent_prepared["user_id"] = resolve_create_user_id(
                        env,
                        parent_prepared.get("user_id"),
                        present="user_id" in parent_prepared,
                    )
                parent_table = parent_model._table
                assert parent_table is not None
                parent_columns = list(parent_prepared.keys()) + [
                    "create_uid",
                    "create_date",
                    "write_uid",
                    "write_date",
                ]
                parent_row_values = list(parent_prepared.values()) + [uid, now, uid, now]
                parent_placeholders = ", ".join("%s" for _ in parent_columns)
                parent_column_sql = ", ".join(
                    f'"{column}"' for column in parent_columns
                )
                parent_query = (
                    f'INSERT INTO "{parent_table}" ({parent_column_sql}) '
                    f"VALUES ({parent_placeholders}) RETURNING id"
                )
                cursor.execute(parent_query, parent_row_values)
                parent_row = cursor.fetchone()
                assert parent_row is not None
                local_vals[fk_field] = int(parent_row["id"])

            prepared = _prepare_values(recordset, local_vals, create=True)
            location_updates = persist_filestore_writes(
                model,
                vals,
                existing=None,
                record=recordset,
            )
            location_updates.update(
                explicit_filestore_locations(model, vals, create=True)
            )
            prepared.update(location_updates)
            columns = list(prepared.keys()) + [
                "create_uid",
                "create_date",
                "write_uid",
                "write_date",
            ]
            row_values = list(prepared.values()) + [uid, now, uid, now]
            placeholders = ", ".join("%s" for _ in columns)
            column_sql = ", ".join(f'"{column}"' for column in columns)
            query = (
                f'INSERT INTO "{table}" ({column_sql}) '
                f"VALUES ({placeholders}) RETURNING id"
            )
            cursor.execute(query, row_values)
            row = cursor.fetchone()
            assert row is not None
            record_id = int(row["id"])
            created_ids.append(record_id)
            x2many_resolved = _apply_x2many_writes(
                cursor,
                env,
                model,
                [record_id],
                x2many_vals,
                create=True,
            )
            recordset._cache_update(
                record_id,
                _cache_vals_with_x2many(
                    {**vals, **location_updates},
                    x2many_resolved.get(record_id, {}),
                ),
            )

    from alycante.orm.models import Recordset as RecordsetCls

    created = RecordsetCls(env, model, created_ids)
    written_fields: set[str] = set()
    for vals in vals_list:
        local_vals, _, _ = _split_values(model, vals)
        written_fields |= local_vals.keys()
        written_fields |= {
            name
            for name in vals
            if (field := model._fields.get(name)) is not None
            and is_filestore_field(field)
        }
    _recompute_stored_after_write(created, written_fields)

    env.cr.commit()
    _invoke_hooks(model, "_on_create", created, vals_list)
    return created


def search(
    recordset: Recordset,
    domain: Sequence[Any] | None = None,
    limit: int | None = None,
    offset: int = 0,
    order: str | None = None,
) -> Recordset:
    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    from alycante.orm.access import (
        and_domains,
        check_access,
        record_access_domain,
    )

    check_access(env, model._name, "read")
    domain = and_domains(record_access_domain(env, model), domain or [])

    domain_query = build_domain_query(domain or [], model)
    query = (
        f"SELECT {domain_query.id_column} FROM {domain_query.from_sql} "
        f"WHERE {domain_query.where_sql}"
    )
    params = list(domain_query.params)
    if order:
        query += f" ORDER BY {parse_order(order, model, domain_query=domain_query)}"
    if limit is not None:
        query += " LIMIT %s"
        params = [*params, limit]
    if offset:
        query += " OFFSET %s"
        params = [*params, offset]

    with env.cr.cursor() as cursor:
        cursor.execute(query, params)
        ids = [int(row["id"]) for row in cursor.fetchall()]

    from alycante.orm.models import Recordset as RecordsetCls

    return RecordsetCls(env, model, ids)


def _related_model_name(field: Any) -> str | None:
    target = getattr(field, "model", None)
    if target is None:
        return None
    if isinstance(target, str):
        return target
    name = getattr(target, "_name", None)
    return name if isinstance(name, str) else None


def _format_display_name(value: Any, record_id: int) -> str:
    if value is None or value == "":
        return f"#{record_id}"
    return str(value)


def _comodel_read_field_names(model_cls: type[Model]) -> list[str]:
    return [
        name
        for name, field in model_cls._fields.items()
        if name != "id"
        and field.store
        and field._type not in _NON_COLUMN_FIELD_TYPES
    ]


def _batch_read_comodel_records(
    env: Any,
    model_name: str,
    ids: Iterable[int],
    *,
    field_names: Sequence[str] | None = None,
) -> dict[int, dict[str, Any]]:
    from alycante.exceptions import MissingError
    from alycante.orm.models import Recordset as RecordsetCls

    id_list = [int(record_id) for record_id in ids]
    if not id_list:
        return {}

    try:
        model_cls = env.registry[model_name]
    except MissingError:
        return {record_id: {"id": record_id} for record_id in id_list}

    resolved_fields = (
        list(field_names)
        if field_names is not None
        else _comodel_read_field_names(model_cls)
    )
    if not resolved_fields:
        resolved_fields = ["id"]

    recordset = RecordsetCls(env, model_cls, id_list)
    rows = read(recordset, resolved_fields, expand_relational=True)
    return {int(row["id"]): row for row in rows}


def _batch_name_get(
    env: Any,
    model_name: str,
    ids: Iterable[int],
) -> dict[int, str]:
    from alycante.exceptions import MissingError
    from alycante.orm.access import filter_readable_ids
    from alycante.orm.models import Recordset as RecordsetCls

    try:
        model_cls = env.registry[model_name]
    except MissingError:
        return {record_id: f"#{record_id}" for record_id in ids}

    # Labels are read with sudo, except on models that scope their own reads:
    # their hidden records keep the "#id" fallback.
    recordset = RecordsetCls(
        env.sudo(), model_cls, filter_readable_ids(env, model_cls, ids)
    )
    return {
        item["id"]: item["display_name"]
        for item in name_get(recordset)
    }


def name_get(recordset: Recordset) -> list[dict[str, Any]]:
    if not recordset._ids:
        return []

    model = recordset._model
    rec_name = model._rec_name_field()
    if rec_name is None:
        return [
            {"id": record_id, "display_name": f"#{record_id}"}
            for record_id in recordset._ids
        ]

    rows = read(recordset, [rec_name], expand_relational=False)
    by_id = {row["id"]: row.get(rec_name) for row in rows}
    return [
        {
            "id": record_id,
            "display_name": _format_display_name(by_id.get(record_id), record_id),
        }
        for record_id in recordset._ids
    ]


def _batch_fetch_one2many(
    env: Any,
    model: type[Model],
    parent_ids: Sequence[int],
    field: Any,
) -> dict[int, list[int]]:
    related_model = _related_model_name(field)
    if related_model is None or not parent_ids:
        return {int(parent_id): [] for parent_id in parent_ids}

    comodel = env.registry[related_model]
    comodel_table = comodel._table
    if comodel_table is None:
        return {int(parent_id): [] for parent_id in parent_ids}

    inverse = field.inverse
    placeholders = ", ".join("%s" for _ in parent_ids)
    query = (
        f'SELECT id, "{inverse}" FROM "{comodel_table}" '
        f'WHERE "{inverse}" IN ({placeholders}) ORDER BY id'
    )

    grouped: dict[int, list[int]] = {int(parent_id): [] for parent_id in parent_ids}
    with env.cr.cursor() as cursor:
        cursor.execute(query, list(parent_ids))
        for row in cursor.fetchall():
            parent_id = row[inverse]
            if parent_id is None:
                continue
            grouped[int(parent_id)].append(int(row["id"]))
    return grouped


def _batch_fetch_many2many(
    env: Any,
    model: type[Model],
    parent_ids: Sequence[int],
    field: Any,
) -> dict[int, list[int]]:
    from alycante.orm.fields_relational import relation_table_spec

    if not parent_ids:
        return {int(parent_id): [] for parent_id in parent_ids}

    spec = relation_table_spec(field, model)
    placeholders = ", ".join("%s" for _ in parent_ids)
    query = (
        f'SELECT "{spec.column1}", "{spec.column2}" FROM "{spec.table}" '
        f'WHERE "{spec.column1}" IN ({placeholders}) ORDER BY "{spec.column2}"'
    )

    grouped: dict[int, list[int]] = {int(parent_id): [] for parent_id in parent_ids}
    with env.cr.cursor() as cursor:
        cursor.execute(query, list(parent_ids))
        for row in cursor.fetchall():
            grouped[int(row[spec.column1])].append(int(row[spec.column2]))
    return grouped


def _load_x2many_values(
    env: Any,
    model: type[Model],
    rows: list[dict[str, Any]],
    field_names: Sequence[str],
) -> None:
    parent_ids = [int(row["id"]) for row in rows]
    if not parent_ids:
        return

    for name in field_names:
        field = model._fields.get(name)
        if field is None:
            continue
        if field._type == "one2many":
            grouped = _batch_fetch_one2many(env, model, parent_ids, field)
        elif field._type == "many2many":
            grouped = _batch_fetch_many2many(env, model, parent_ids, field)
        else:
            continue
        for row in rows:
            row[name] = grouped.get(int(row["id"]), [])


def _expand_relational_values(
    env: Any,
    model: type[Model],
    rows: list[dict[str, Any]],
    field_names: Sequence[str],
) -> None:
    from alycante.orm.access import filter_readable_ids

    many2one_ids: dict[tuple[str, str], set[int]] = {}
    x2many_ids: dict[tuple[str, str], set[int]] = {}
    for row in rows:
        for name in field_names:
            field = model._fields.get(name)
            if field is None:
                continue
            field_type = field._type
            if field_type in {"many2one", "one2one"}:
                value = row.get(name)
                if value is None:
                    continue
                related_model = _related_model_name(field)
                if related_model is None:
                    continue
                many2one_ids.setdefault((name, related_model), set()).add(int(value))
            elif field_type in {"one2many", "many2many"}:
                value = row.get(name)
                if value is None:
                    continue
                related_model = _related_model_name(field)
                if related_model is None:
                    continue
                if isinstance(value, list):
                    ids = [int(item) for item in value]
                else:
                    ids = [int(value)]
                if related_model in env.registry:
                    ids = filter_readable_ids(env, env.registry[related_model], ids)
                    row[name] = ids
                x2many_ids.setdefault((name, related_model), set()).update(ids)

    display_names: dict[tuple[str, str], dict[int, str]] = {}
    for (_field_name, related_model), ids in many2one_ids.items():
        display_names[(_field_name, related_model)] = _batch_name_get(
            env,
            related_model,
            ids,
        )
    for (_field_name, related_model), ids in x2many_ids.items():
        display_names[(_field_name, related_model)] = _batch_name_get(
            env,
            related_model,
            ids,
        )

    for row in rows:
        for name in field_names:
            field = model._fields.get(name)
            if field is None:
                continue
            field_type = field._type
            if field_type in {"many2one", "one2one"}:
                value = row.get(name)
                if value is None:
                    continue
                related_model = _related_model_name(field)
                record_id = int(value)
                if related_model is None:
                    row[name] = {"id": record_id, "display_name": str(record_id)}
                    continue
                labels = display_names.get((name, related_model), {})
                row[name] = {
                    "id": record_id,
                    "display_name": labels.get(record_id, f"#{record_id}"),
                }
            elif field_type in {"one2many", "many2many"}:
                value = row.get(name)
                if value is None:
                    row[name] = {"ids": [], "count": 0, "records": []}
                    continue
                if isinstance(value, list):
                    ids = [int(item) for item in value]
                else:
                    ids = [int(value)]
                related_model = _related_model_name(field)
                records_by_id: dict[int, dict[str, Any]] = {}
                if related_model is not None and ids:
                    records_by_id = _batch_read_comodel_records(
                        env,
                        related_model,
                        ids,
                    )
                labels = (
                    display_names.get((name, related_model), {})
                    if related_model is not None
                    else {}
                )
                records: list[dict[str, Any]] = []
                for record_id in ids:
                    full_record = records_by_id.get(record_id)
                    if full_record is not None:
                        record_payload = dict(full_record)
                    else:
                        record_payload = {"id": record_id}
                    if "display_name" not in record_payload:
                        record_payload["display_name"] = labels.get(
                            record_id,
                            f"#{record_id}",
                        )
                    records.append(record_payload)
                row[name] = {
                    "ids": ids,
                    "count": len(ids),
                    "records": records,
                }


def read(
    recordset: Recordset,
    fields: Sequence[str] | None = None,
    *,
    expand_relational: bool = False,
) -> list[dict[str, Any]]:
    from alycante.orm.access import assert_records_readable, check_access

    check_access(recordset.env, recordset._model._name, "read")
    assert_records_readable(recordset)

    if not recordset._ids:
        return []

    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    if fields is None:
        field_names = _all_readable_field_names(recordset)
    else:
        field_names = _resolve_read_field_names(
            model,
            fields,
        )

    local_field_names = [
        name
        for name in field_names
        if _is_local_column_field(model._fields[name])
    ]
    delegated_field_names = [
        name
        for name in field_names
        if getattr(model._fields[name], "inherited", False)
    ]
    inherits = _inherits_map(model)
    fk_field_names = list(inherits.values()) if delegated_field_names else []

    child_columns = ["id"]
    for name in local_field_names:
        if name not in child_columns:
            child_columns.append(name)
    for name in fk_field_names:
        if name not in child_columns:
            child_columns.append(name)
    for name in extra_filestore_select_columns(model, field_names):
        if name not in child_columns:
            child_columns.append(name)

    column_sql = ", ".join(f'"{column}"' for column in child_columns)
    placeholders = ", ".join("%s" for _ in recordset._ids)
    query = (
        f'SELECT {column_sql} FROM "{table}" '
        f"WHERE id IN ({placeholders}) ORDER BY id"
    )

    with env.cr.cursor() as cursor:
        cursor.execute(query, list(recordset._ids))
        rows = cursor.fetchall()

    result: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {"id": int(row["id"])}
        fk_values: dict[str, int | None] = {}
        for name in local_field_names:
            field = model._fields.get(name)
            if field is None:
                continue
            value = field.convert_to_record(row[name])
            item[name] = value
            recordset._cache_set(item["id"], name, value)
        for fk_name in fk_field_names:
            if fk_name not in row:
                continue
            fk_value = row[fk_name]
            fk_values[fk_name] = int(fk_value) if fk_value is not None else None
            if fk_name in field_names:
                item[fk_name] = fk_values[fk_name]
        result.append((item, fk_values))

    merged_result: list[dict[str, Any]] = []
    for item, fk_values in result:
        merged_result.append(item)

    hydrate_filestore_rows(model, merged_result, rows, field_names, recordset)

    if delegated_field_names:
        from alycante.orm.models import Recordset as RecordsetCls

        for parent_name, fk_field in inherits.items():
            parent_field_names = [
                name
                for name in delegated_field_names
                if model._fields[name].inherited_from == parent_name
            ]
            if not parent_field_names:
                continue

            parent_ids = [
                fk_values[fk_field]
                for item, fk_values in result
                if fk_values.get(fk_field) is not None
            ]
            if not parent_ids:
                continue

            parent_model = env.registry[parent_name]
            parent_recordset = RecordsetCls(env, parent_model, parent_ids)
            parent_rows = read(
                parent_recordset,
                parent_field_names,
                expand_relational=expand_relational,
            )
            parent_by_id = {row["id"]: row for row in parent_rows}
            for item, fk_values in result:
                parent_id = fk_values.get(fk_field)
                if parent_id is None:
                    continue
                parent_data = parent_by_id.get(parent_id, {})
                for name in parent_field_names:
                    value = parent_data.get(name)
                    item[name] = value
                    recordset._cache_set(item["id"], name, value)

    x2many_field_names = [
        name
        for name in field_names
        if (field := model._fields.get(name)) is not None
        and field._type in _NON_COLUMN_FIELD_TYPES
    ]
    if x2many_field_names:
        _load_x2many_values(env, model, merged_result, x2many_field_names)
        for row in merged_result:
            for name in x2many_field_names:
                recordset._cache_set(row["id"], name, row.get(name, []))

    if expand_relational:
        _expand_relational_values(env, model, merged_result, field_names)

    non_stored_computed_field_names = [
        name
        for name in field_names
        if _is_non_stored_computed_field(model._fields[name])
    ]
    if non_stored_computed_field_names:
        from alycante.orm.compute import recompute_fields

        recompute_fields(recordset, non_stored_computed_field_names)
        model_cache = recordset._cache().get(model._name, {})
        for row in merged_result:
            record_id = int(row["id"])
            record_cache = model_cache.get(record_id, {})
            for name in non_stored_computed_field_names:
                row[name] = record_cache.get(name)

    return merged_result


def write(recordset: Recordset, vals: dict[str, Any]) -> bool:
    from alycante.orm.access import (
        access_enforced,
        check_record_operation,
        validate_owner_assignment,
    )

    check_record_operation(recordset, "write", vals=vals)
    validate_owner_assignment(recordset.env, recordset._model, vals)

    if not recordset._ids:
        return True

    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    local_vals, delegated_vals, x2many_vals = _split_values(model, vals)
    _check_one2many_link_access(env, model, recordset._ids, x2many_vals)
    prepared = _prepare_values(recordset, local_vals)
    filestore_touch = has_filestore_writes(model, vals)

    if delegated_vals:
        from alycante.orm.models import Recordset as RecordsetCls

        inherits = _inherits_map(model)
        fk_rows = read(recordset, list(inherits.values()))
        fk_by_id = {row["id"]: row for row in fk_rows}

        for parent_name, parent_field_vals in delegated_vals.items():
            if not parent_field_vals:
                continue
            fk_field = inherits[parent_name]
            parent_ids = [
                row[fk_field]
                for row_id, row in fk_by_id.items()
                if row.get(fk_field) is not None
            ]
            if not parent_ids:
                continue
            parent_model = env.registry[parent_name]
            parent_env = env.sudo() if access_enforced(env) else env
            parent_recordset = RecordsetCls(parent_env, parent_model, parent_ids)
            write(parent_recordset, parent_field_vals)

    if not prepared and not delegated_vals and not x2many_vals and not filestore_touch:
        return True

    _invoke_hooks(model, "_check_write", recordset, vals)

    now = _utcnow()
    uid = env.uid
    old_locations: set[str] = set()
    new_locations: set[str] = set()

    with env.cr.cursor() as cursor:
        if filestore_touch:
            existing_rows = fetch_filestore_context(
                cursor,
                model,
                list(recordset._ids),
            )
            existing = existing_rows[0] if existing_rows else None
            location_updates = persist_filestore_writes(
                model,
                vals,
                existing=existing,
                record=recordset,
            )
            if location_updates:
                old_locations = collect_locations_from_rows(
                    existing_rows,
                    list(location_updates),
                )
                new_locations = {
                    value for value in location_updates.values() if value
                }
                prepared.update(location_updates)

        if prepared:
            assignments = [f'"{name}" = %s' for name in prepared]
            assignments.extend(['"write_uid" = %s', '"write_date" = %s'])
            params = [*prepared.values(), uid, now]
            placeholders = ", ".join("%s" for _ in recordset._ids)
            query = (
                f'UPDATE "{table}" SET {", ".join(assignments)} '
                f"WHERE id IN ({placeholders})"
            )
            cursor.execute(query, [*params, *recordset._ids])

        x2many_resolved = (
            _apply_x2many_writes(
                cursor,
                env,
                model,
                list(recordset._ids),
                x2many_vals,
            )
            if x2many_vals
            else {}
        )

    cache_vals = dict(vals)
    cache_vals.update(
        {name: value for name, value in prepared.items() if is_filestore_location_field(model, name)}
    )
    for record_id in recordset._ids:
        recordset._cache_update(
            record_id,
            _cache_vals_with_x2many(cache_vals, x2many_resolved.get(record_id, {})),
        )

    written_fields = set(prepared.keys()) if prepared else set()
    written_fields |= {
        name
        for name in vals
        if (field := model._fields.get(name)) is not None and is_filestore_field(field)
    }
    if written_fields:
        _recompute_stored_after_write(recordset, written_fields)
        _recompute_remote_after_comodel_write(recordset, written_fields)

    env.cr.commit()

    _invoke_hooks(model, "_on_write", recordset, vals)

    release_unreferenced_locations(env, model, old_locations - new_locations)

    return True


def update(recordset: Recordset, vals: dict[str, Any]) -> bool:
    return write(recordset, vals)


def unlink(recordset: Recordset) -> bool:
    from alycante.orm.access import access_enforced, check_record_operation

    check_record_operation(recordset, "unlink")

    if not recordset._ids:
        return True

    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    inherits = _inherits_map(model)
    cascade_parents: list[tuple[str, list[int]]] = []
    if inherits:
        fk_rows = read(recordset, list(inherits.values()))
        for parent_name, fk_field in inherits.items():
            fk_field_obj = model._fields[fk_field]
            if getattr(fk_field_obj, "ondelete", "restrict") != "cascade":
                continue
            parent_ids = [
                int(row[fk_field])
                for row in fk_rows
                if row.get(fk_field) is not None
            ]
            if parent_ids:
                cascade_parents.append((parent_name, parent_ids))

    placeholders = ", ".join("%s" for _ in recordset._ids)
    query = f'DELETE FROM "{table}" WHERE id IN ({placeholders})'

    old_locations: set[str] = set()
    loc_names = location_column_names(model)

    with env.cr.cursor() as cursor:
        if loc_names:
            existing_rows = fetch_filestore_context(
                cursor,
                model,
                list(recordset._ids),
            )
            old_locations = collect_locations_from_rows(existing_rows, loc_names)
        cursor.execute(query, list(recordset._ids))

    env.cr.commit()
    _invoke_hooks(model, "_on_unlink", recordset)
    recordset._cache_clear()

    release_unreferenced_locations(env, model, old_locations)

    if cascade_parents:
        from alycante.orm.models import Recordset as RecordsetCls

        for parent_name, parent_ids in cascade_parents:
            parent_model = env.registry[parent_name]
            parent_env = env.sudo() if access_enforced(env) else env
            parent_recordset = RecordsetCls(parent_env, parent_model, parent_ids)
            unlink(parent_recordset)

    return True


def exists(recordset: Recordset) -> Recordset:
    if not recordset._ids:
        from alycante.orm.models import Recordset as RecordsetCls

        return RecordsetCls(recordset.env, recordset._model, ())

    found = search(recordset, [("id", "in", list(recordset._ids))])
    existing_ids = [record_id for record_id in recordset._ids if record_id in found.ids]
    from alycante.orm.models import Recordset as RecordsetCls

    return RecordsetCls(recordset.env, recordset._model, existing_ids)
