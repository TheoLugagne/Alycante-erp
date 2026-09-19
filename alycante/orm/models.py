"""Model metaclass, registry, recordsets, and CRUD."""

from __future__ import annotations

import inspect
from typing import Any, ClassVar, Iterable, Iterator, Sequence

from alycante.exceptions import AlycanteError, MissingError
from alycante.orm import commands
from alycante.orm.domains import parse_domain
from alycante.orm.fields import Field
from alycante.orm.fields_numerics import Integer
from alycante.orm.fields_textual import Char
from alycante.orm.inheritance import (
    ClassicalSpec,
    DelegationSpec,
    ExtensionSpec,
    InheritanceMode,
    classical_parents,
    classify_model,
    extension_target,
    merge_classical_fields,
    merge_classical_methods,
    merge_delegation_fields,
    merge_extension_fields,
    merge_extension_methods,
    restore_model_inheritance_state,
    snapshot_model_inheritance_state,
    sort_extensions,
    validate_delegation_inherits,
)

_CACHE_MISS = object()


class ModelRegistry:
    """Maps technical model names (``demo.contact``) to model classes."""

    def __init__(self) -> None:
        self._models: dict[str, type[Model]] = {}
        self._pending_extensions: dict[str, list[ExtensionSpec]] = {}
        self._pending_classical: list[ClassicalSpec] = []
        self._pending_delegation: list[DelegationSpec] = []

    def register(self, model_cls: type[Model]) -> None:
        name = model_cls._name
        if not name:
            raise AlycanteError(f"Model {model_cls.__name__!r} has no _name.")
        if name in self._models:
            existing = self._models[name]
            if existing is not model_cls:
                raise AlycanteError(f"Model {name!r} is already registered.")
            return
        snapshot_model_inheritance_state(model_cls)
        self._models[name] = model_cls

    def register_extension(self, model_cls: type[Model]) -> None:
        target = extension_target(model_cls)
        addon = getattr(model_cls, "_addon", None) or ""
        sequence = getattr(model_cls, "_sequence", 16)
        spec = ExtensionSpec(cls=model_cls, addon=addon, sequence=sequence)
        self._pending_extensions.setdefault(target, []).append(spec)

    def register_classical(self, model_cls: type[Model]) -> None:
        self.register(model_cls)
        addon = getattr(model_cls, "_addon", None) or ""
        spec = ClassicalSpec(cls=model_cls, addon=addon)
        self._pending_classical.append(spec)

    def register_delegation(self, model_cls: type[Model]) -> None:
        self.register(model_cls)
        addon = getattr(model_cls, "_addon", None) or ""
        spec = DelegationSpec(cls=model_cls, addon=addon)
        self._pending_delegation.append(spec)

    def _resolve_classical_models(self) -> None:
        pending = list(self._pending_classical)
        resolved_names = {
            name
            for name, model in self._models.items()
            if classify_model(model) is not InheritanceMode.classical
        }

        while pending:
            progress = False
            next_pending: list[ClassicalSpec] = []
            for spec in pending:
                child = spec.cls
                parent_names = classical_parents(child)
                missing = [
                    parent_name
                    for parent_name in parent_names
                    if parent_name not in self._models
                ]
                if missing:
                    raise AlycanteError(
                        "Cannot resolve model inheritance; unknown classical parent "
                        f"model(s) for {child._name!r}: "
                        + ", ".join(repr(name) for name in missing)
                        + "."
                    )
                if not all(
                    parent_name in resolved_names for parent_name in parent_names
                ):
                    next_pending.append(spec)
                    continue

                parents = [self._models[parent_name] for parent_name in parent_names]
                restore_model_inheritance_state(child)
                child._fields = merge_classical_fields(child, parents)
                merge_classical_methods(child, parents)
                child._inherit_parents = tuple(parents)
                resolved_names.add(child._name)
                progress = True

            if not progress:
                child_names = ", ".join(sorted(spec.cls._name for spec in pending))
                raise AlycanteError(
                    "Cannot resolve model inheritance; circular classical inheritance "
                    f"involving: {child_names}."
                )
            pending = next_pending

    def _resolve_delegation_models(self) -> None:
        for spec in self._pending_delegation:
            child = spec.cls
            inherits = getattr(child, "_inherits", None)
            if not inherits:
                continue

            missing = [
                parent_name
                for parent_name in inherits
                if parent_name not in self._models
            ]
            if missing:
                raise AlycanteError(
                    "Cannot resolve model inheritance; unknown delegation parent "
                    f"model(s) for {child._name!r}: "
                    + ", ".join(repr(name) for name in missing)
                    + "."
                )

            validate_delegation_inherits(child, inherits)
            parents = {name: self._models[name] for name in inherits}
            restore_model_inheritance_state(child)
            child._fields = merge_delegation_fields(child, inherits, parents)
            child._inherits_map = dict(inherits)
            child._delegation_parents = tuple(parents[name] for name in inherits)

    def resolve_inheritance(self) -> None:
        """Merge pending extension and classical inheritance onto registered models."""
        missing: list[str] = []
        for target_name, specs in self._pending_extensions.items():
            if not specs:
                continue
            if target_name not in self._models:
                ext_names = ", ".join(sorted(spec.cls.__name__ for spec in specs))
                missing.append(
                    f"{target_name!r} (required by extension class(es): {ext_names})"
                )

        if missing:
            raise AlycanteError(
                "Cannot resolve model inheritance; unknown extension target model(s): "
                + ", ".join(missing)
                + "."
            )

        for target_name in sorted(self._pending_extensions):
            specs = self._pending_extensions[target_name]
            if not specs:
                continue

            base = self._models[target_name]
            restore_model_inheritance_state(base)
            sorted_specs = sort_extensions(specs)
            base._fields = merge_extension_fields(base, sorted_specs)
            merge_extension_methods(base, sorted_specs)
            base._extension_classes = tuple(spec.cls for spec in sorted_specs)

        self._resolve_classical_models()
        self._resolve_delegation_models()

        from alycante.orm.compute import validate_computed_fields
        from alycante.orm.fields_relational import validate_relational_fields
        from alycante.orm.filestore import validate_filestore_fields
        from alycante.orm.onchange import validate_onchange_handlers

        validate_relational_fields(self)
        validate_computed_fields(self)
        validate_onchange_handlers(self)
        validate_filestore_fields(self)

    def get(self, name: str) -> type[Model]:
        try:
            return self._models[name]
        except KeyError as exc:
            raise MissingError(f"Model {name!r} is not registered.") from exc

    def __getitem__(self, name: str) -> type[Model]:
        return self.get(name)

    def __contains__(self, name: str) -> bool:
        return name in self._models

    def __iter__(self) -> Iterator[type[Model]]:
        return iter(self._models.values())

    def items(self) -> Iterable[tuple[str, type[Model]]]:
        return self._models.items()

    def values(self) -> Iterable[type[Model]]:
        return self._models.values()

    def clear(self) -> None:
        self._models.clear()
        self._pending_extensions.clear()
        self._pending_classical.clear()
        self._pending_delegation.clear()

    def unregister(self, name: str) -> None:
        self._models.pop(name, None)

    def _reapply_extension_inheritance(self, target_names: set[str]) -> None:
        """Restore and re-merge extensions onto *target_names* after an addon unload."""
        if not target_names:
            return

        for target_name in sorted(target_names):
            base = self._models.get(target_name)
            if base is None:
                continue

            remaining_specs = self._pending_extensions.get(target_name, [])
            restore_model_inheritance_state(base)
            if remaining_specs:
                sorted_specs = sort_extensions(remaining_specs)
                base._fields = merge_extension_fields(base, sorted_specs)
                merge_extension_methods(base, sorted_specs)
                base._extension_classes = tuple(spec.cls for spec in sorted_specs)
            else:
                base._extension_classes = ()

        from alycante.orm.compute import validate_computed_fields
        from alycante.orm.fields_relational import validate_relational_fields
        from alycante.orm.filestore import validate_filestore_fields
        from alycante.orm.onchange import validate_onchange_handlers

        validate_relational_fields(self)
        validate_computed_fields(self)
        validate_onchange_handlers(self)
        validate_filestore_fields(self)

    def unregister_prefix(self, prefix: str) -> None:
        slug = prefix.rstrip(".")
        normalized_prefix = f"{slug}."

        affected_targets: set[str] = set()
        for target_name, model in self._models.items():
            extension_classes = getattr(model, "_extension_classes", ())
            if any(getattr(cls, "_addon", None) == slug for cls in extension_classes):
                affected_targets.add(target_name)
        for target, specs in self._pending_extensions.items():
            if any(spec.addon == slug for spec in specs):
                affected_targets.add(target)

        for name in [key for key in self._models if key.startswith(normalized_prefix)]:
            del self._models[name]
        for target, specs in list(self._pending_extensions.items()):
            remaining = [spec for spec in specs if spec.addon != slug]
            if remaining:
                self._pending_extensions[target] = remaining
            else:
                del self._pending_extensions[target]
        self._pending_classical = [
            spec for spec in self._pending_classical if spec.addon != slug
        ]
        self._pending_delegation = [
            spec for spec in self._pending_delegation if spec.addon != slug
        ]
        self._reapply_extension_inheritance(affected_targets)


registry = ModelRegistry()


def _model_name_to_table(name: str) -> str:
    return name.replace(".", "_")


def _collect_fields(
    bases: tuple[type, ...],
    namespace: dict[str, Any],
) -> dict[str, Field]:
    fields: dict[str, Field] = {}
    for base in bases:
        base_fields = getattr(base, "_fields", None)
        if base_fields:
            for field_name, field in base_fields.items():
                fields[field_name] = field.copy()
                fields[field_name].name = field_name
    for key, value in namespace.items():
        if isinstance(value, Field):
            field = value.copy()
            field.name = key
            if field.string is None:
                field.string = key.replace("_", " ").title()
            fields[key] = field
    if "id" not in fields:
        id_field = Integer(readonly=True, string="ID")
        id_field.name = "id"
        fields["id"] = id_field
    return fields


class MetaModel(type):
    """Build model classes, collect fields, and register them."""

    def __new__(
        mcs,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        **kwargs: Any,
    ):
        inherit = namespace.get("_inherit")
        model_name = namespace.get("_name")
        if model_name is None and isinstance(inherit, str):
            model_name = inherit
            namespace["_name"] = model_name

        if "_addon" not in namespace:
            loading_addon = getattr(Model, "_loading_addon", None)
            if loading_addon:
                namespace["_addon"] = loading_addon

        if "_register" in namespace:
            register = namespace["_register"]
        elif name == "Model":
            register = False
        else:
            register = bool(model_name)

        fields = _collect_fields(bases, namespace)
        if register and namespace.get("_addon"):
            from alycante.orm.fields_relational import Many2One

            if "user_id" not in fields:
                user_field = Many2One(
                    "core.users",
                    ondelete="set null",
                    index=True,
                    string="User",
                )
                user_field.name = "user_id"
                fields["user_id"] = user_field
            if "group_id" not in fields:
                group_field = Many2One(
                    "core.groups",
                    ondelete="set null",
                    index=True,
                    string="Group",
                )
                group_field.name = "group_id"
                fields["group_id"] = group_field
        namespace["_fields"] = fields

        if model_name and namespace.get("_table") is None:
            namespace["_table"] = _model_name_to_table(model_name)

        cls = super().__new__(mcs, name, bases, namespace, **kwargs)

        if register and model_name:
            target_registry = getattr(cls, "_registry", registry)
            mode = classify_model(cls)
            if mode is InheritanceMode.extension:
                target_registry.register_extension(cls)
            elif mode is InheritanceMode.classical:
                target_registry.register_classical(cls)
            elif mode is InheritanceMode.delegation:
                target_registry.register_delegation(cls)
            else:
                target_registry.register(cls)

        return cls


_CREATE_WRAPPER_ATTR = "_create_wrapper_cls"


class _CreateContext:
    """Bind an empty recordset to a model instance for cooperative ``create`` overrides."""

    __slots__ = ("_recordset",)

    def __init__(self, recordset: Recordset) -> None:
        object.__setattr__(self, "_recordset", recordset)

    @property
    def env(self) -> Any:
        return self._recordset.env


def _create_wrapper_class(model: type[Model]) -> type:
    """Return a caller class inheriting *model* so ``super().create()`` works."""
    cached = getattr(model, _CREATE_WRAPPER_ATTR, None)
    if cached is not None:
        return cached

    wrapper = type(
        f"_{model.__name__}CreateCaller",
        (model, _CreateContext),
        {},
    )
    setattr(model, _CREATE_WRAPPER_ATTR, wrapper)
    return wrapper


class Recordset:
    """Immutable container ``(env, model, ids)`` exposing CRUD and field access."""

    __slots__ = ("env", "_model", "_ids", "_draft")

    def __init__(
        self,
        env: Any,
        model: type[Model],
        ids: Iterable[int] | int | None = None,
        *,
        draft: bool = False,
    ) -> None:
        object.__setattr__(self, "env", env)
        object.__setattr__(self, "_model", model)
        object.__setattr__(self, "_draft", draft)
        if ids is None:
            ids_tuple: tuple[int, ...] = ()
        elif isinstance(ids, int):
            ids_tuple = (ids,)
        else:
            ids_tuple = tuple(int(record_id) for record_id in ids)
        object.__setattr__(self, "_ids", ids_tuple)

    @property
    def id(self) -> int:
        self.ensure_one()
        return self._ids[0]

    @property
    def ids(self) -> tuple[int, ...]:
        return self._ids

    def __len__(self) -> int:
        return len(self._ids)

    def __bool__(self) -> bool:
        return bool(self._ids)

    def __iter__(self) -> Iterator[Recordset]:
        for record_id in self._ids:
            yield Recordset(self.env, self._model, (record_id,), draft=self._draft)

    def __getitem__(self, index: int | slice) -> Recordset:
        if isinstance(index, slice):
            return Recordset(
                self.env,
                self._model,
                self._ids[index],
                draft=self._draft,
            )
        return Recordset(
            self.env,
            self._model,
            (self._ids[index],),
            draft=self._draft,
        )

    def __repr__(self) -> str:
        return f"{self._model.__name__}({list(self._ids)})"

    def ensure_one(self) -> Recordset:
        if len(self._ids) == 1:
            return self
        if not self._ids:
            raise MissingError(f"Expected one {self._model._name!r} record, got none.")
        raise AlycanteError(
            f"Expected one {self._model._name!r} record, got {len(self._ids)}."
        )

    def browse(self, ids: Iterable[int] | int) -> Recordset:
        if isinstance(ids, int):
            return Recordset(self.env, self._model, (ids,))
        return Recordset(self.env, self._model, ids)

    def _field_writes_to_cache_only(self, field: Field) -> bool:
        """Return whether field assignment should update the cache only."""
        if self._draft:
            return True
        if getattr(field, "compute", None):
            return True
        return not field.store

    def __setattr__(self, name: str, value: Any) -> None:
        if name in self.__slots__:
            object.__setattr__(self, name, value)
            return

        field = self._model._fields.get(name)
        if field is None:
            raise AttributeError(
                f"{self._model.__name__!r} object has no attribute {name!r}"
            )
        if name == "id":
            raise AlycanteError("The id field cannot be assigned.")

        self.ensure_one()
        converted = field.convert(value)
        if self._field_writes_to_cache_only(field):
            self._cache_set(self._ids[0], name, converted)
            return

        raise AlycanteError(
            f"Direct assignment to stored field {name!r} is not allowed; use write()."
        )

    def exists(self) -> Recordset:
        return commands.exists(self)

    def search(
        self,
        domain: Sequence[Any] | None = None,
        limit: int | None = None,
        offset: int = 0,
        order: str | None = None,
    ) -> Recordset:
        return commands.search(self, domain, limit, offset, order)

    def create(self, vals_list: dict[str, Any] | Sequence[dict[str, Any]]) -> Recordset:
        if self._ids:
            raise ValueError("create() must be called on an empty recordset.")

        caller = _create_wrapper_class(self._model)(self)
        if isinstance(vals_list, dict):
            return caller.create(vals_list)

        created_ids: list[int] = []
        for vals in vals_list:
            created = caller.create(vals)
            created_ids.extend(created._ids)
        return Recordset(self.env, self._model, created_ids)

    def read(
        self,
        fields: Sequence[str] | None = None,
        *,
        expand_relational: bool = False,
    ) -> list[dict[str, Any]]:
        return commands.read(self, fields, expand_relational=expand_relational)

    def name_get(self) -> list[dict[str, Any]]:
        return commands.name_get(self)

    def write(self, vals: dict[str, Any]) -> bool:
        return commands.write(self, vals)

    def update(self, vals: dict[str, Any]) -> bool:
        return commands.update(self, vals)

    def unlink(self) -> bool:
        return commands.unlink(self)

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._model, name, None)
        if attr is not None and not isinstance(attr, (classmethod, staticmethod)):
            func = inspect.unwrap(attr)
            if inspect.isfunction(func):
                return lambda *args, _func=func, **kwargs: _func(self, *args, **kwargs)
        if name.startswith("_"):
            raise AttributeError(name)
        field = self._model._fields.get(name)
        if field is None:
            raise AttributeError(
                f"{self._model.__name__!r} object has no attribute {name!r}"
            )
        self.ensure_one()
        cached = self._cache_get(self._ids[0], name)
        if cached is not _CACHE_MISS:
            return cached
        rows = self.read([name])
        if not rows:
            raise MissingError(
                f"Record {self._ids[0]!r} does not exist on {self._model._name!r}."
            )
        return rows[0][name]

    def _cache(self) -> dict[str, dict[int, dict[str, Any]]]:
        cache = getattr(self.env, "cache", None)
        if cache is None:
            cache = {}
            self.env.cache = cache
        return cache

    def _cache_get(self, record_id: int, field_name: str) -> Any:
        return self._cache().get(self._model._name, {}).get(record_id, {}).get(
            field_name, _CACHE_MISS
        )

    def _cache_set(self, record_id: int, field_name: str, value: Any) -> None:
        model_cache = self._cache().setdefault(self._model._name, {})
        record_cache = model_cache.setdefault(record_id, {})
        record_cache[field_name] = value

    def _cache_update(self, record_id: int, vals: dict[str, Any]) -> None:
        for field_name, value in vals.items():
            if field_name in self._model._fields:
                field = self._model._fields[field_name]
                self._cache_set(record_id, field_name, field.convert(value))

    def _cache_clear(self) -> None:
        model_cache = self._cache().get(self._model._name)
        if not model_cache:
            return
        for record_id in self._ids:
            model_cache.pop(record_id, None)


class Model(metaclass=MetaModel):
    """Base ORM model; use :class:`Recordset` for database operations."""

    _name: ClassVar[str | None] = None
    _inherit: ClassVar[str | list[str] | None] = None
    _inherits: ClassVar[dict[str, str] | None] = None
    _table: ClassVar[str | None] = None
    _description: ClassVar[str | None] = None
    _rec_name: ClassVar[str] = "name"
    _register: ClassVar[bool] = False
    _auto: ClassVar[bool] = True
    _sequence: ClassVar[int] = 16
    _addon: ClassVar[str | None] = None
    _loading_addon: ClassVar[str | None] = None
    _fields: ClassVar[dict[str, Field]]
    _extension_classes: ClassVar[tuple[type[Model], ...]] = ()
    _inherit_parents: ClassVar[tuple[type[Model], ...]] = ()
    _inherits_map: ClassVar[dict[str, str]] = {}
    _delegation_parents: ClassVar[tuple[type[Model], ...]] = ()
    _registry: ClassVar[ModelRegistry] = registry

    yaml_ref = Char(readonly=True, index=True, unique=True)

    @classmethod
    def _rec_name_field(cls) -> str | None:
        """Return the field used for display names, or ``None`` for ``#id`` fallback."""
        rec_name = cls._rec_name
        if rec_name in cls._fields:
            return rec_name
        for name, field in cls._fields.items():
            if name == "id":
                continue
            if field._type == "char":
                return name
        return None

    @classmethod
    def _recordset(cls, env: Any, ids: Iterable[int] | int | None = None) -> Recordset:
        return Recordset(env, cls, ids)

    def create(self, vals: dict[str, Any] | Sequence[dict[str, Any]]) -> Recordset:
        """Create records. Override on subclasses; *self* is a create caller."""
        from alycante.orm.commands import create as create_command

        return create_command(self._recordset, vals)


def resolve_model(name: str) -> type[Model] | None:
    """Resolve a technical model name (``demo.contact``) from active registries."""
    seen: set[int] = set()
    for reg in (registry, Model._registry):
        reg_id = id(reg)
        if reg_id in seen:
            continue
        seen.add(reg_id)
        if name in reg:
            return reg[name]
    return None


__all__ = [
    "MetaModel",
    "Model",
    "ModelRegistry",
    "Recordset",
    "parse_domain",
    "registry",
    "resolve_model",
]
