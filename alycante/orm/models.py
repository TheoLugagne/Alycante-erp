"""Model metaclass, registry, recordsets, and CRUD."""

from __future__ import annotations

from typing import Any, ClassVar, Iterable, Iterator, Sequence

from alycante.exceptions import AlycanteError, MissingError
from alycante.orm import commands
from alycante.orm.domains import parse_domain
from alycante.orm.fields import Field
from alycante.orm.fields_numerics import Integer

_CACHE_MISS = object()


class ModelRegistry:
    """Maps technical model names (``demo.contact``) to model classes."""

    def __init__(self) -> None:
        self._models: dict[str, type[Model]] = {}

    def register(self, model_cls: type[Model]) -> None:
        name = model_cls._name
        if not name:
            raise AlycanteError(f"Model {model_cls.__name__!r} has no _name.")
        if name in self._models:
            existing = self._models[name]
            if existing is not model_cls:
                raise AlycanteError(f"Model {name!r} is already registered.")
            return
        self._models[name] = model_cls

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

    def unregister(self, name: str) -> None:
        self._models.pop(name, None)

    def unregister_prefix(self, prefix: str) -> None:
        for name in [key for key in self._models if key.startswith(prefix)]:
            del self._models[name]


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
        model_name = namespace.get("_name")
        if "_register" in namespace:
            register = namespace["_register"]
        elif name == "Model":
            register = False
        else:
            register = bool(model_name)

        fields = _collect_fields(bases, namespace)
        namespace["_fields"] = fields

        if model_name and namespace.get("_table") is None:
            namespace["_table"] = _model_name_to_table(model_name)

        cls = super().__new__(mcs, name, bases, namespace, **kwargs)

        if register and model_name:
            target_registry = getattr(cls, "_registry", registry)
            target_registry.register(cls)

        return cls


class Recordset:
    """Immutable container ``(env, model, ids)`` exposing CRUD and field access."""

    __slots__ = ("env", "_model", "_ids")

    def __init__(
        self,
        env: Any,
        model: type[Model],
        ids: Iterable[int] | int | None = None,
    ) -> None:
        self.env = env
        self._model = model
        if ids is None:
            self._ids: tuple[int, ...] = ()
        elif isinstance(ids, int):
            self._ids = (ids,)
        else:
            self._ids = tuple(int(record_id) for record_id in ids)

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
            yield Recordset(self.env, self._model, (record_id,))

    def __getitem__(self, index: int | slice) -> Recordset:
        if isinstance(index, slice):
            return Recordset(self.env, self._model, self._ids[index])
        return Recordset(self.env, self._model, (self._ids[index],))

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
        return commands.create(self, vals_list)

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
    _table: ClassVar[str | None] = None
    _description: ClassVar[str | None] = None
    _rec_name: ClassVar[str] = "name"
    _register: ClassVar[bool] = False
    _auto: ClassVar[bool] = True
    _fields: ClassVar[dict[str, Field]]
    _registry: ClassVar[ModelRegistry] = registry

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
