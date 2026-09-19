"""ORM environment binding cursor, user, registry, and transaction cache."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from alycante.orm.models import ModelRegistry, Recordset, registry

if TYPE_CHECKING:
    from alycante.sql_db import Connection


class Environment:
    """Execution context for ORM operations."""

    __slots__ = ("_cr", "uid", "context", "registry", "cache", "su", "_access_cache")

    def __init__(
        self,
        cr: Connection,
        uid: int = 1,
        context: dict[str, Any] | None = None,
        registry: ModelRegistry | None = None,
        *,
        cache: dict[str, dict[int, dict[str, Any]]] | None = None,
        su: bool = False,
        access_cache: dict[str, Any] | None = None,
    ) -> None:
        self._cr = cr
        self.uid = uid
        self.context = dict(context or {})
        self.registry = registry or globals()["registry"]
        self.cache = cache if cache is not None else {}
        self.su = su
        self._access_cache = access_cache if access_cache is not None else {}

    @property
    def cr(self) -> Connection:
        """Return the cursor for this thread, reconnecting if the socket died.

        Test doubles (not ``sql_db.Connection``) are returned as-is. Live SQL
        connections always go through :func:`db_connect` so Django's threaded
        ``runserver`` does not share a closed or other-thread connection.
        """
        from alycante.sql_db import Connection as SqlConnection
        from alycante.sql_db import db_connect

        bound = self._cr
        if bound is not None and not isinstance(bound, SqlConnection):
            return bound
        return db_connect()

    @cr.setter
    def cr(self, value: Connection) -> None:
        self._cr = value

    def __getitem__(self, model_name: str) -> Recordset:
        model = self.registry[model_name]
        return model._recordset(self)

    def __repr__(self) -> str:
        return f"Environment(uid={self.uid}, su={self.su}, models={len(list(self.registry))})"

    def _clone(
        self,
        *,
        uid: int | None = None,
        context: dict[str, Any] | None = None,
        su: bool | None = None,
        access_cache: dict[str, Any] | None = None,
    ) -> Environment:
        return Environment(
            self._cr,
            self.uid if uid is None else uid,
            self.context if context is None else context,
            self.registry,
            cache=self.cache,
            su=self.su if su is None else su,
            access_cache=access_cache,
        )

    def with_context(self, **kwargs: Any) -> Environment:
        """Return a new environment sharing the transaction cache."""
        return self._clone(
            context={**self.context, **kwargs},
            access_cache=self._access_cache,
        )

    def with_user(self, user_id: int) -> Environment:
        """Return an environment scoped to *user_id* with ACL enforced."""
        return self._clone(uid=int(user_id), su=False)

    def sudo(self, user_id: int | None = None) -> Environment:
        """Return an environment that bypasses model and record ACL."""
        return self._clone(
            uid=self.uid if user_id is None else int(user_id),
            su=True,
        )

    def clear_cache(self) -> None:
        """Drop all cached field values for the current transaction."""
        self.cache.clear()
        self._access_cache.clear()


__all__ = [
    "Environment",
]
