"""ORM environment binding cursor, user, registry, and transaction cache."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from alycante.orm.models import ModelRegistry, Recordset, registry

if TYPE_CHECKING:
    from alycante.sql_db import Connection


class Environment:
    """Execution context for ORM operations."""

    __slots__ = ("cr", "uid", "context", "registry", "cache")

    def __init__(
        self,
        cr: Connection,
        uid: int = 1,
        context: dict[str, Any] | None = None,
        registry: ModelRegistry | None = None,
        *,
        cache: dict[str, dict[int, dict[str, Any]]] | None = None,
    ) -> None:
        self.cr = cr
        self.uid = uid
        self.context = dict(context or {})
        self.registry = registry or globals()["registry"]
        self.cache = cache if cache is not None else {}

    def __getitem__(self, model_name: str) -> Recordset:
        model = self.registry[model_name]
        return model._recordset(self)

    def __repr__(self) -> str:
        return f"Environment(uid={self.uid}, models={len(list(self.registry))})"

    def with_context(self, **kwargs: Any) -> Environment:
        """Return a new environment sharing the transaction cache."""
        return Environment(
            self.cr,
            self.uid,
            {**self.context, **kwargs},
            self.registry,
            cache=self.cache,
        )

    def sudo(self, user_id: int | None = None) -> Environment:
        """Return an environment acting as *user_id* (permissions stub)."""
        return Environment(
            self.cr,
            user_id if user_id is not None else 1,
            self.context,
            self.registry,
            cache=self.cache,
        )

    def clear_cache(self) -> None:
        """Drop all cached field values for the current transaction."""
        self.cache.clear()


__all__ = [
    "Environment",
]
