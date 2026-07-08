"""CRUD command implementations for :class:`~alycante.orm.models.Recordset`."""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Iterable, Sequence

from alycante.orm.domains import parse_domain, parse_order

if TYPE_CHECKING:
    from collections.abc import Collection

    from alycante.orm.models import Model, Recordset
    from .types import ValuesType

_NON_COLUMN_FIELD_TYPES = frozenset({"one2many", "many2many"})


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _stored_field_names(recordset: Recordset) -> list[str]:
    return [
        name
        for name, field in recordset._model._fields.items()
        if name != "id"
        and field.store
        and field._type not in _NON_COLUMN_FIELD_TYPES
    ]


def _prepare_values(recordset: Recordset, vals: dict[str, Any]) -> dict[str, Any]:
    model = recordset._model
    prepared: dict[str, Any] = {}
    for name, value in vals.items():
        field = model._fields.get(name)
        if field is None or not field.store or field._type in _NON_COLUMN_FIELD_TYPES:
            continue
        if field.readonly:
            continue
        converted = field.convert(value)
        field.validate(converted, record=recordset if recordset._ids else None)
        prepared[name] = field.convert_to_column(converted)
    return prepared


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

    created_ids: list[int] = []
    now = _utcnow()
    uid = env.uid

    with env.cr.cursor() as cursor:
        for vals in vals_list:
            prepared = _prepare_values(recordset, vals)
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
            recordset._cache_update(record_id, vals)

    env.cr.commit()
    from alycante.orm.models import Recordset as RecordsetCls

    return RecordsetCls(env, model, created_ids)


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

    where_sql, params = parse_domain(domain or [], model)
    query = f'SELECT id FROM "{table}" WHERE {where_sql}'
    if order:
        query += f" ORDER BY {parse_order(order, model)}"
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


def _batch_name_get(
    env: Any,
    model_name: str,
    ids: Iterable[int],
) -> dict[int, str]:
    from alycante.exceptions import MissingError
    from alycante.orm.models import Recordset as RecordsetCls

    try:
        model_cls = env.registry[model_name]
    except MissingError:
        return {record_id: f"#{record_id}" for record_id in ids}

    recordset = RecordsetCls(env, model_cls, ids)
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


def _expand_relational_values(
    env: Any,
    model: type[Model],
    rows: list[dict[str, Any]],
    field_names: Sequence[str],
) -> None:
    many2one_ids: dict[tuple[str, str], set[int]] = {}
    for row in rows:
        for name in field_names:
            field = model._fields.get(name)
            if field is None or field._type not in {"many2one", "one2one"}:
                continue
            value = row.get(name)
            if value is None:
                continue
            related_model = _related_model_name(field)
            if related_model is None:
                continue
            many2one_ids.setdefault((name, related_model), set()).add(int(value))

    display_names: dict[tuple[str, str], dict[int, str]] = {}
    for (_field_name, related_model), ids in many2one_ids.items():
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
                    row[name] = {"ids": [], "count": 0}
                elif isinstance(value, list):
                    row[name] = {"ids": list(value), "count": len(value)}
                else:
                    ids = [int(value)]
                    row[name] = {"ids": ids, "count": len(ids)}


def read(
    recordset: Recordset,
    fields: Sequence[str] | None = None,
    *,
    expand_relational: bool = False,
) -> list[dict[str, Any]]:
    if not recordset._ids:
        return []

    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    if fields is None:
        field_names = _stored_field_names(recordset)
    else:
        from alycante.http.metadata import resolve_model_read_fields

        field_names = resolve_model_read_fields(
            model,
            [name for name in fields if name != "id"],
        )

    columns = ["id", *field_names]
    column_sql = ", ".join(f'"{column}"' for column in columns)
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
        for name in field_names:
            field = model._fields.get(name)
            if field is None:
                continue
            value = field.convert_to_record(row[name])
            item[name] = value
            recordset._cache_set(item["id"], name, value)
        result.append(item)

    if expand_relational:
        _expand_relational_values(env, model, result, field_names)
    return result


def write(recordset: Recordset, vals: dict[str, Any]) -> bool:
    if not recordset._ids:
        return True

    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    prepared = _prepare_values(recordset, vals)
    if not prepared:
        return True

    now = _utcnow()
    uid = env.uid
    assignments = [f'"{name}" = %s' for name in prepared]
    assignments.extend(
        ['"write_uid" = %s', '"write_date" = %s']
    )
    params = [*prepared.values(), uid, now]
    placeholders = ", ".join("%s" for _ in recordset._ids)
    query = (
        f'UPDATE "{table}" SET {", ".join(assignments)} '
        f"WHERE id IN ({placeholders})"
    )

    with env.cr.cursor() as cursor:
        cursor.execute(query, [*params, *recordset._ids])

    for record_id in recordset._ids:
        recordset._cache_update(record_id, vals)
    env.cr.commit()

    on_write = getattr(model, "_on_write", None)
    if on_write is not None:
        on_write(recordset, prepared)

    return True


def update(recordset: Recordset, vals: dict[str, Any]) -> bool:
    return write(recordset, vals)


def unlink(recordset: Recordset) -> bool:
    if not recordset._ids:
        return True

    model = recordset._model
    env = recordset.env
    table = model._table
    assert table is not None

    placeholders = ", ".join("%s" for _ in recordset._ids)
    query = f'DELETE FROM "{table}" WHERE id IN ({placeholders})'

    with env.cr.cursor() as cursor:
        cursor.execute(query, list(recordset._ids))

    recordset._cache_clear()
    env.cr.commit()
    return True


def exists(recordset: Recordset) -> Recordset:
    if not recordset._ids:
        from alycante.orm.models import Recordset as RecordsetCls

        return RecordsetCls(recordset.env, recordset._model, ())

    found = search(recordset, [("id", "in", list(recordset._ids))])
    existing_ids = [record_id for record_id in recordset._ids if record_id in found.ids]
    from alycante.orm.models import Recordset as RecordsetCls

    return RecordsetCls(recordset.env, recordset._model, existing_ids)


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
    def clear(cls, ids: Collection[int]) -> CommandValue:
        return cls.CLEAR, 0, ids

    @classmethod
    def set(cls, values: ValuesType) -> CommandValue:
        return cls.SET, 0, values


if TYPE_CHECKING:
    CommandValue = tuple[Command, int, ValuesType | Collection[int]]
