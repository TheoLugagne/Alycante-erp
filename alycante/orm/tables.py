"""PostgreSQL table bootstrap from ORM model definitions."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from alycante.exceptions import AlycanteError

if TYPE_CHECKING:
    from alycante.orm.fields_relational import RelationTableSpec
    from alycante.orm.models import Model, ModelRegistry
    from alycante.sql_db import Connection

_IDENTIFIER_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_VARCHAR_TYPE_RE = re.compile(r"^VARCHAR(?:\((\d+)\))?$")

_NON_COLUMN_FIELD_TYPES = frozenset({"one2many", "many2many"})


def _is_physical_column(field: Any) -> bool:
    return bool(
        field.store
        and field._type not in _NON_COLUMN_FIELD_TYPES
        and not getattr(field, "inherited", False)
    )

_AUDIT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("create_uid", "INTEGER"),
    ("create_date", "TIMESTAMP"),
    ("write_uid", "INTEGER"),
    ("write_date", "TIMESTAMP"),
)


def _quote_ident(name: str) -> str:
    if not _IDENTIFIER_RE.match(name):
        raise AlycanteError(f"Invalid SQL identifier: {name!r}.")
    return f'"{name}"'


def _parse_varchar(sql_type: str) -> tuple[bool, int] | None:
    """Return ``(unbounded, length)`` for a ``VARCHAR`` declaration.

    ``None`` means *sql_type* is not a ``VARCHAR``.
    """
    match = _VARCHAR_TYPE_RE.fullmatch(sql_type.strip())
    if match is None:
        return None
    raw_length = match.group(1)
    if raw_length is None:
        return (True, 0)
    return (False, int(raw_length))


def _wider_varchar_type(row: dict[str, Any], desired_sql_type: str) -> str | None:
    """Return a wider ``VARCHAR`` type when *desired_sql_type* no longer fits.

    Rows that omit ``data_type`` (schema-sync test doubles) are left unchanged.
    Unbounded columns and non-``VARCHAR`` columns are left unchanged. A shorter
    declared length does not narrow the column.
    """
    parsed = _parse_varchar(desired_sql_type)
    if parsed is None or "data_type" not in row:
        return None
    if row.get("data_type") != "character varying":
        return None

    current = row.get("character_maximum_length")
    if current is None:
        return None
    try:
        current_len = int(current)
    except (TypeError, ValueError):
        return None

    unbounded, length = parsed
    if unbounded:
        return "VARCHAR"
    if length > current_len:
        return f"VARCHAR({length})"
    return None


class TableManager:
    """Create PostgreSQL tables from registered ORM models."""

    def init_model(self, model: type[Model], cr: Connection) -> None:
        """Create the model table if it does not exist."""
        if not getattr(model, "_auto", True):
            return

        table = model._table
        if not table:
            raise AlycanteError(f"Model {model._name!r} has no _table.")

        column_defs = self._column_definitions(model)
        audit_defs = ", ".join(
            f"{_quote_ident(name)} {sql_type} NULL" for name, sql_type in _AUDIT_COLUMNS
        )
        field_defs = ", ".join(column_defs)
        body = f"id SERIAL PRIMARY KEY"
        if field_defs:
            body = f"{body}, {field_defs}"
        if audit_defs:
            body = f"{body}, {audit_defs}"

        query = f"CREATE TABLE IF NOT EXISTS {_quote_ident(table)} ({body})"
        with cr.cursor() as cursor:
            cursor.execute(query)

    def init_relation_table(self, spec: RelationTableSpec, cr: Connection) -> None:
        """Create a Many2Many association table if it does not exist."""
        col1 = _quote_ident(spec.column1)
        col2 = _quote_ident(spec.column2)
        owner = _quote_ident(spec.owner_table)
        comodel = _quote_ident(spec.comodel_table)
        body = (
            f"{col1} INTEGER NOT NULL REFERENCES {owner}(id) ON DELETE CASCADE, "
            f"{col2} INTEGER NOT NULL REFERENCES {comodel}(id) ON DELETE CASCADE, "
            f"UNIQUE ({col1}, {col2})"
        )
        query = (
            f"CREATE TABLE IF NOT EXISTS {_quote_ident(spec.table)} ({body})"
        )
        with cr.cursor() as cursor:
            cursor.execute(query)
            self._ensure_relation_indexes(spec, cursor)

    def init_registry(self, registry: ModelRegistry, cr: Connection) -> None:
        """Create tables for every model in *registry*."""
        from alycante.orm.models import Model

        previous_registry = Model._registry
        Model._registry = registry
        try:
            for model in registry:
                self.init_model(model, cr)
                with cr.cursor() as cursor:
                    self._ensure_indexes(model, cursor)
            for spec in self._collect_relation_specs(registry):
                self.init_relation_table(spec, cr)
            cr.commit()
        except Exception:
            cr.rollback()
            raise
        finally:
            Model._registry = previous_registry

    def sync_model_schema(self, model: type[Model], cr: Connection) -> None:
        """Add missing columns and indexes for an existing model table.

        New columns are always created as ``NULL``able, even when the field is
        ``required=True``, so existing rows are not rejected during upgrade.

        v1 scope: add missing tables (via :meth:`init_model`), columns, and
        indexes. Bounded ``VARCHAR`` columns are widened when the model now
        declares a longer or unbounded ``VARCHAR`` (for example a ``Selection``
        key grew). Columns are not narrowed, retyped, or dropped.
        """
        if not getattr(model, "_auto", True):
            return

        table = model._table
        if not table:
            raise AlycanteError(f"Model {model._name!r} has no _table.")

        with cr.cursor() as cursor:
            existing = self._existing_columns(cursor, table)
            if not existing:
                return

            for name, sql_type in self._sync_column_specs(model):
                if name not in existing:
                    query = (
                        f"ALTER TABLE {_quote_ident(table)} "
                        f"ADD COLUMN {_quote_ident(name)} {sql_type} NULL"
                    )
                    self._execute_schema_change(cr, cursor, query, table)
                    continue
                wider = _wider_varchar_type(existing[name], sql_type)
                if wider is None:
                    continue
                query = (
                    f"ALTER TABLE {_quote_ident(table)} "
                    f"ALTER COLUMN {_quote_ident(name)} TYPE {wider}"
                )
                self._execute_schema_change(cr, cursor, query, table)

            self._ensure_indexes(model, cursor)

    def _execute_schema_change(
        self,
        cr: Connection,
        cursor: Any,
        query: str,
        table: str,
    ) -> None:
        """Run DDL, clearing leftover lock holders once if PostgreSQL times out."""
        from psycopg2.errors import LockNotAvailable

        from alycante.sql_db import terminate_stale_backends

        try:
            cursor.execute(query)
            return
        except LockNotAvailable:
            terminate_stale_backends(cr, min_age_seconds=0)
        try:
            cursor.execute(query)
        except LockNotAvailable as exc:
            raise AlycanteError(
                f"Could not lock table {table!r} for schema sync. "
                "Another PostgreSQL session is holding the table."
            ) from exc

    def sync_registry(self, registry: ModelRegistry, cr: Connection) -> None:
        """Ensure tables exist and add any missing columns (upgrade path).

        After adding location columns, leftover TEXT columns of ``filestore=``
        fields are copied into the filestore and dropped.
        """
        from alycante.orm.filestore import migrate_legacy_filestore_columns
        from alycante.orm.models import Model

        previous_registry = Model._registry
        Model._registry = registry
        try:
            for model in registry:
                self.init_model(model, cr)
                cr.commit()
            for model in registry:
                self.sync_model_schema(model, cr)
                cr.commit()
            for spec in self._collect_relation_specs(registry):
                self.init_relation_table(spec, cr)
                cr.commit()
            migrate_legacy_filestore_columns(registry, cr)
            cr.commit()
        except Exception:
            cr.rollback()
            raise
        finally:
            Model._registry = previous_registry

    def drop_model(self, model: type[Model], cr: Connection) -> None:
        """Drop the PostgreSQL table for *model*, if it exists."""
        if not getattr(model, "_auto", True):
            return

        table = model._table
        if not table:
            raise AlycanteError(f"Model {model._name!r} has no _table.")

        with cr.cursor() as cursor:
            cursor.execute(f"DROP TABLE IF EXISTS {_quote_ident(table)} CASCADE")

    def drop_addon(self, registry: ModelRegistry, cr: Connection, slug: str) -> None:
        """Drop tables for every model whose name starts with ``{slug}.``."""
        from alycante.orm.fields_relational import Many2Many, relation_table_spec

        prefix = f"{slug}."
        models = [
            model
            for name, model in registry.items()
            if name.startswith(prefix) and getattr(model, "_auto", True)
        ]

        tables: set[str] = set()
        for model in models:
            table = model._table
            if table:
                tables.add(table)
            for field in model._fields.values():
                if isinstance(field, Many2Many):
                    tables.add(relation_table_spec(field, model).table)

        if not tables:
            tables.update(self._discover_addon_tables(cr, slug))
        else:
            tables.update(self._discover_addon_relation_tables(cr, slug))

        if not tables:
            return

        try:
            with cr.cursor() as cursor:
                for table in sorted(tables):
                    cursor.execute(
                        f"DROP TABLE IF EXISTS {_quote_ident(table)} CASCADE"
                    )
            cr.commit()
        except Exception:
            cr.rollback()
            raise

    def _discover_addon_tables(self, cr: Connection, slug: str) -> set[str]:
        """Return physical table names for *slug* when models are not registered."""
        if not _IDENTIFIER_RE.match(slug):
            return set()

        pattern = f"{slug}_%"
        with cr.cursor() as cursor:
            cursor.execute(
                """
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public' AND tablename LIKE %s
                """,
                (pattern,),
            )
            rows = cursor.fetchall()

        tables: set[str] = set()
        for row in rows:
            name = row["tablename"]
            if isinstance(name, str) and _IDENTIFIER_RE.match(name):
                tables.add(name)
        return tables

    def _discover_addon_relation_tables(self, cr: Connection, slug: str) -> set[str]:
        """Return Many2Many association tables for *slug* (``{slug}_%_rel``)."""
        if not _IDENTIFIER_RE.match(slug):
            return set()

        pattern = f"{slug}_%_rel"
        with cr.cursor() as cursor:
            cursor.execute(
                """
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public' AND tablename LIKE %s
                """,
                (pattern,),
            )
            rows = cursor.fetchall()

        tables: set[str] = set()
        for row in rows:
            name = row["tablename"]
            if isinstance(name, str) and _IDENTIFIER_RE.match(name):
                tables.add(name)
        return tables

    def _collect_relation_specs(
        self, registry: ModelRegistry
    ) -> list[RelationTableSpec]:
        """Return deduplicated Many2Many association table specs for *registry*."""
        from alycante.orm.fields_relational import Many2Many, relation_table_spec

        seen_tables: set[str] = set()
        specs: list[RelationTableSpec] = []
        for model in registry:
            for field in model._fields.values():
                if not isinstance(field, Many2Many):
                    continue
                spec = relation_table_spec(field, model)
                if spec.table in seen_tables:
                    continue
                seen_tables.add(spec.table)
                specs.append(spec)
        return specs

    def _ensure_relation_indexes(self, spec: RelationTableSpec, cursor: Any) -> None:
        table = _quote_ident(spec.table)
        for column in (spec.column1, spec.column2):
            index_name = f"{spec.table}_{column}_index"
            query = (
                f"CREATE INDEX IF NOT EXISTS {_quote_ident(index_name)} "
                f"ON {table} ({_quote_ident(column)})"
            )
            cursor.execute(query)

    def _column_definitions(self, model: type[Model]) -> list[str]:
        columns: list[str] = []
        for name, field in model._fields.items():
            if name == "id":
                continue
            if not _is_physical_column(field):
                continue

            null = "NOT NULL" if field.required else "NULL"
            columns.append(
                f"{_quote_ident(name)} {field.column_type} {null}"
            )
        return columns

    def _sync_column_specs(self, model: type[Model]) -> list[tuple[str, str]]:
        """Return ``(column_name, sql_type)`` pairs that should exist on the table."""
        columns: list[tuple[str, str]] = []
        for name, field in model._fields.items():
            if name == "id":
                continue
            if not _is_physical_column(field):
                continue
            columns.append((name, field.column_type))
        columns.extend(_AUDIT_COLUMNS)
        return columns

    def _existing_columns(self, cursor: Any, table: str) -> dict[str, dict[str, Any]]:
        cursor.execute(
            """
            SELECT column_name, data_type, character_maximum_length
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = %s
            """,
            (table,),
        )
        found: dict[str, dict[str, Any]] = {}
        for row in cursor.fetchall():
            name = row["column_name"]
            if isinstance(name, str):
                found[name] = row
        return found

    def _ensure_indexes(self, model: type[Model], cursor: Any) -> None:
        table = model._table
        assert table is not None

        for name, field in model._fields.items():
            if name == "id" or not field.index or not _is_physical_column(field):
                continue

            index_name = f"{table}_{name}_index"
            query = (
                f"CREATE INDEX IF NOT EXISTS {_quote_ident(index_name)} "
                f"ON {_quote_ident(table)} ({_quote_ident(name)})"
            )
            cursor.execute(query)


def init_registry(registry: ModelRegistry, cr: Connection) -> None:
    """Convenience wrapper around :meth:`TableManager.init_registry`."""
    TableManager().init_registry(registry, cr)


def sync_registry(registry: ModelRegistry, cr: Connection) -> None:
    """Convenience wrapper around :meth:`TableManager.sync_registry`."""
    TableManager().sync_registry(registry, cr)


def drop_addon_tables(registry: ModelRegistry, cr: Connection, slug: str) -> None:
    """Convenience wrapper around :meth:`TableManager.drop_addon`."""
    TableManager().drop_addon(registry, cr, slug)


__all__ = [
    "TableManager",
    "drop_addon_tables",
    "init_registry",
    "sync_registry",
]
