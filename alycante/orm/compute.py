"""Computed field validation, dependency paths, and recomputation."""

from __future__ import annotations

import inspect
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from alycante.decorators.depends import get_depends_fields
from alycante.exceptions import AlycanteError

if TYPE_CHECKING:
    from alycante.orm.models import Model, ModelRegistry, Recordset

from alycante.orm.models import _CACHE_MISS


@dataclass(frozen=True)
class DependsPath:
    """Parsed dependency path from ``@depends`` metadata."""

    raw: str
    local_field: str
    remote_field: str | None
    comodel: str | None


@dataclass(frozen=True)
class RemoteComputeSpec:
    """Cross-model trigger when a comodel field changes."""

    owner_model: str
    owner_fk: str
    computed_field: str
    compute_method: str


def _related_model_name(field: Any) -> str | None:
    target = getattr(field, "model", None)
    if target is None:
        return None
    if isinstance(target, str):
        return target
    name = getattr(target, "_name", None)
    return name if isinstance(name, str) else None


def parse_depends_path(model: type[Model], path: str) -> DependsPath:
    """Parse a flat or single-hop dotted dependency path."""
    segments = path.split(".")
    if len(segments) > 2:
        raise AlycanteError(
            f"Multi-hop compute dependency {path!r} on model {model._name!r} "
            "is not supported; use a single dot (for example 'partner_id.name')."
        )

    local_field = segments[0]
    remote_field = segments[1] if len(segments) == 2 else None
    comodel: str | None = None

    if remote_field is not None:
        fk_field = model._fields.get(local_field)
        if fk_field is None:
            raise AlycanteError(
                f"Compute dependency {path!r} on model {model._name!r} references "
                f"unknown field {local_field!r}."
            )
        if fk_field._type != "many2one":
            raise AlycanteError(
                f"Compute dependency {path!r} on model {model._name!r} requires "
                f"{local_field!r} to be a Many2One field, not {fk_field._type!r}."
            )
        comodel = _related_model_name(fk_field)
        if comodel is None:
            raise AlycanteError(
                f"Compute dependency {path!r} on model {model._name!r} cannot resolve "
                f"the comodel for Many2One field {local_field!r}."
            )

    return DependsPath(
        raw=path,
        local_field=local_field,
        remote_field=remote_field,
        comodel=comodel,
    )


def _validate_compute_method(
    model: type[Model],
    field_name: str,
    method_name: str,
) -> Any:
    method = getattr(model, method_name, None)
    if method is None or not callable(method):
        raise AlycanteError(
            f"Computed field {model._name!r}.{field_name!r} references missing "
            f"compute method {method_name!r}."
        )

    func = inspect.unwrap(method)
    if not inspect.isfunction(func):
        raise AlycanteError(
            f"Compute method {model._name!r}.{method_name!r} must be a function."
        )

    signature = inspect.signature(func)
    params = [
        param
        for name, param in signature.parameters.items()
        if name != "self"
        and param.kind
        not in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        )
    ]
    if params:
        raise AlycanteError(
            f"Compute method {model._name!r}.{method_name!r} must only accept "
            f"'self', got extra parameter(s): "
            + ", ".join(param.name for param in params)
            + "."
        )

    depends = get_depends_fields(func)
    if not depends:
        raise AlycanteError(
            f"Compute method {model._name!r}.{method_name!r} for field "
            f"{field_name!r} is missing @depends metadata."
        )
    return func


def _validate_depends_paths(
    registry: ModelRegistry,
    model: type[Model],
    field_name: str,
    depends: tuple[str, ...],
) -> list[DependsPath]:
    parsed: list[DependsPath] = []
    for raw in depends:
        path = parse_depends_path(model, raw)
        local_field = model._fields.get(path.local_field)
        if local_field is None:
            raise AlycanteError(
                f"Compute dependency {raw!r} on {model._name!r}.{field_name!r} "
                f"references unknown field {path.local_field!r}."
            )
        if path.remote_field is not None:
            assert path.comodel is not None
            comodel = registry.get(path.comodel)
            remote_field = comodel._fields.get(path.remote_field)
            if remote_field is None:
                raise AlycanteError(
                    f"Compute dependency {raw!r} on {model._name!r}.{field_name!r} "
                    f"references unknown field {path.remote_field!r} on comodel "
                    f"{path.comodel!r}."
                )
        parsed.append(path)
    return parsed


def _detect_compute_cycles(model: type[Model], computed_fields: set[str]) -> None:
    graph: dict[str, set[str]] = {}
    for field_name in computed_fields:
        field = model._fields[field_name]
        method_name = field.compute
        assert method_name is not None
        depends = get_depends_fields(getattr(model, method_name))
        deps: set[str] = set()
        for raw in depends:
            local = parse_depends_path(model, raw).local_field
            local_field = model._fields.get(local)
            if local_field is not None and getattr(local_field, "compute", None):
                deps.add(local)
        graph[field_name] = deps

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            raise AlycanteError(
                f"Cyclic compute dependencies detected on model {model._name!r} "
                f"involving field {node!r}."
            )
        if node in visited:
            return
        visiting.add(node)
        for dep in graph.get(node, ()):
            if dep in computed_fields:
                visit(dep)
        visiting.remove(node)
        visited.add(node)

    for field_name in computed_fields:
        visit(field_name)


def _build_model_compute_metadata(
    registry: ModelRegistry,
    model: type[Model],
) -> None:
    field_computed_by: dict[str, str] = {}
    compute_methods: dict[str, Any] = {}
    depends_inverse: dict[str, set[str]] = {}
    parsed_by_field: dict[str, list[DependsPath]] = {}

    for field_name, field in model._fields.items():
        compute_method = getattr(field, "compute", None)
        if not compute_method:
            continue

        func = _validate_compute_method(model, field_name, compute_method)
        depends = get_depends_fields(func)
        paths = _validate_depends_paths(registry, model, field_name, depends)

        field_computed_by[field_name] = compute_method
        compute_methods[compute_method] = func
        parsed_by_field[field_name] = paths

        for path in paths:
            depends_inverse.setdefault(path.local_field, set()).add(field_name)

    computed_fields = set(field_computed_by)
    if computed_fields:
        _detect_compute_cycles(model, computed_fields)

    model._field_computed_by = field_computed_by
    model._compute_methods = compute_methods
    model._depends_inverse = depends_inverse
    model._compute_depends_paths = parsed_by_field


def _register_remote_compute_triggers(registry: ModelRegistry) -> None:
    for model_name, model in registry.items():
        model._remote_compute_triggers = {}

    for model_name, model in registry.items():
        for field_name, paths in getattr(model, "_compute_depends_paths", {}).items():
            compute_method = model._field_computed_by[field_name]
            for path in paths:
                if path.remote_field is None or path.comodel is None:
                    continue
                comodel = registry.get(path.comodel)
                spec = RemoteComputeSpec(
                    owner_model=model_name,
                    owner_fk=path.local_field,
                    computed_field=field_name,
                    compute_method=compute_method,
                )
                triggers = comodel._remote_compute_triggers.setdefault(
                    path.remote_field,
                    [],
                )
                triggers.append(spec)


def validate_computed_fields(registry: ModelRegistry) -> None:
    """Validate computed field definitions and build compute metadata."""
    for model in registry.values():
        _build_model_compute_metadata(registry, model)
    _register_remote_compute_triggers(registry)


def _is_computed_field(field: Any) -> bool:
    return bool(getattr(field, "compute", None))


def _computed_field_names(model: type[Model]) -> set[str]:
    return {
        name
        for name, field in model._fields.items()
        if _is_computed_field(field)
    }


def _expand_with_computed_dependencies(
    model: type[Model],
    field_names: set[str],
) -> set[str]:
    computed = _computed_field_names(model)
    expanded = set(field_names) & computed
    if not expanded:
        return expanded

    while True:
        added: set[str] = set()
        for field_name in expanded:
            field = model._fields[field_name]
            method_name = field.compute
            assert method_name is not None
            depends = get_depends_fields(getattr(model, method_name))
            for raw in depends:
                local = parse_depends_path(model, raw).local_field
                local_field = model._fields.get(local)
                if local_field is not None and _is_computed_field(local_field):
                    if local not in expanded:
                        added.add(local)
        if not added:
            break
        expanded |= added
    return expanded


def _topological_compute_order(
    model: type[Model],
    field_names: set[str],
) -> list[str]:
    graph: dict[str, set[str]] = {}
    for field_name in field_names:
        field = model._fields[field_name]
        method_name = field.compute
        assert method_name is not None
        depends = get_depends_fields(getattr(model, method_name))
        deps: set[str] = set()
        for raw in depends:
            local = parse_depends_path(model, raw).local_field
            if local in field_names and _is_computed_field(model._fields[local]):
                deps.add(local)
        graph[field_name] = deps

    indegree = {name: len(graph.get(name, ())) for name in field_names}
    queue = deque(name for name in field_names if indegree[name] == 0)
    order: list[str] = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for field_name in field_names:
            if node in graph.get(field_name, ()):
                indegree[field_name] -= 1
                if indegree[field_name] == 0:
                    queue.append(field_name)

    if len(order) != len(field_names):
        raise AlycanteError(
            f"Cyclic compute dependencies detected on model {model._name!r}."
        )
    return order


def recompute_fields(
    recordset: Recordset,
    field_names: set[str] | list[str] | None = None,
) -> None:
    """Recompute computed fields and store results in the record cache."""
    if not recordset._ids:
        return

    model = recordset._model
    if field_names is None:
        targets = _computed_field_names(model)
    else:
        targets = _expand_with_computed_dependencies(model, set(field_names))

    if not targets:
        return

    order = _topological_compute_order(model, targets)
    for field_name in order:
        compute_method = model._fields[field_name].compute
        assert compute_method is not None
        method = getattr(model, compute_method)
        method(recordset)


def _stored_computed_field_names(
    model: type[Model],
    field_names: set[str],
) -> list[str]:
    return [
        name
        for name in field_names
        if _is_computed_field(model._fields[name]) and model._fields[name].store
    ]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def persist_stored_computed(
    recordset: Recordset,
    field_names: set[str] | list[str],
) -> None:
    """Flush stored computed field values from the cache to PostgreSQL."""
    if not recordset._ids or not field_names:
        return

    model = recordset._model
    table = model._table
    if table is None:
        raise AlycanteError(f"Model {model._name!r} has no _table.")

    stored_fields = _stored_computed_field_names(model, set(field_names))
    if not stored_fields:
        return

    now = _utcnow()
    uid = recordset.env.uid

    with recordset.env.cr.cursor() as cursor:
        for record_id in recordset._ids:
            assignments: list[str] = []
            params: list[Any] = []
            for name in stored_fields:
                field = model._fields[name]
                value = recordset._cache_get(record_id, name)
                if value is _CACHE_MISS:
                    continue
                assignments.append(f'"{name}" = %s')
                params.append(field.convert_to_column(value))
            if not assignments:
                continue
            assignments.extend(['"write_uid" = %s', '"write_date" = %s'])
            params.extend([uid, now, record_id])
            query = (
                f'UPDATE "{table}" SET {", ".join(assignments)} '
                f"WHERE id = %s"
            )
            cursor.execute(query, params)


def recompute_and_persist(
    recordset: Recordset,
    field_names: set[str] | list[str] | None = None,
) -> None:
    """Recompute computed fields and persist stored results to PostgreSQL."""
    if not recordset._ids:
        return

    model = recordset._model
    if field_names is None:
        targets = _computed_field_names(model)
    else:
        targets = _expand_with_computed_dependencies(model, set(field_names))

    if not targets:
        return

    recompute_fields(recordset, targets)
    stored_fields = _stored_computed_field_names(model, targets)
    if stored_fields:
        persist_stored_computed(recordset, stored_fields)


def triggered_computed_fields(
    model: type[Model],
    written_field_names: set[str] | list[str],
) -> set[str]:
    """Return computed fields that should be recomputed after *written_field_names*."""
    depends_inverse = getattr(model, "_depends_inverse", None)
    if not depends_inverse:
        return set()

    triggered: set[str] = set()
    for name in written_field_names:
        triggered |= depends_inverse.get(name, set())
    if not triggered:
        return set()
    return _expand_with_computed_dependencies(model, triggered)


def recompute_onchange_fields(
    recordset: Recordset,
    field_names: set[str] | list[str] | None = None,
) -> None:
    """Recompute computed fields for a draft form recordset (cache only)."""
    recompute_fields(recordset, field_names)


def recompute_remote_triggers(
    recordset: Recordset,
    written_field_names: set[str] | list[str],
) -> None:
    """Recompute owner-model computed fields when comodel columns change."""
    if not recordset._ids or not written_field_names:
        return

    model = recordset._model
    triggers = getattr(model, "_remote_compute_triggers", None)
    if not triggers:
        return

    from alycante.orm.models import Recordset as RecordsetCls

    env = recordset.env
    registry = env.registry
    comodel_ids = list(recordset._ids)

    for field_name in written_field_names:
        specs = triggers.get(field_name)
        if not specs:
            continue
        for spec in specs:
            owner_model = registry.get(spec.owner_model)
            owner_table = owner_model._table
            if owner_table is None:
                continue

            with env.cr.cursor() as cursor:
                placeholders = ", ".join("%s" for _ in comodel_ids)
                query = (
                    f'SELECT id FROM "{owner_table}" '
                    f'WHERE "{spec.owner_fk}" IN ({placeholders})'
                )
                cursor.execute(query, comodel_ids)
                owner_ids = [int(row["id"]) for row in cursor.fetchall()]

            if not owner_ids:
                continue

            owners = RecordsetCls(env, owner_model, owner_ids)
            recompute_and_persist(owners, [spec.computed_field])


__all__ = [
    "DependsPath",
    "RemoteComputeSpec",
    "parse_depends_path",
    "persist_stored_computed",
    "recompute_and_persist",
    "recompute_fields",
    "recompute_onchange_fields",
    "recompute_remote_triggers",
    "triggered_computed_fields",
    "validate_computed_fields",
]
