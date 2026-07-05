"""PostgreSQL connection layer (psycopg2)."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Mapping, Sequence

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

from alycante.exceptions import AlycanteError

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_dotenv_loaded = False
_thread_local = threading.local()


def _ensure_dotenv_loaded() -> None:
    global _dotenv_loaded
    if _dotenv_loaded:
        return
    env_file = _PROJECT_ROOT / ".env"
    if env_file.is_file():
        load_dotenv(env_file)
    _dotenv_loaded = True


def get_connection_params() -> dict[str, Any]:
    """Read PostgreSQL connection settings from the project ``.env`` file."""
    _ensure_dotenv_loaded()

    import os

    db_name = os.getenv("DB_NAME")
    db_user = os.getenv("DB_USER")
    if not db_name:
        raise AlycanteError("DB_NAME is required in .env")
    if not db_user:
        raise AlycanteError("DB_USER is required in .env")

    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": db_name,
        "user": db_user,
        "password": os.getenv("DB_PASSWORD", ""),
    }


class Cursor:
    """Lightweight cursor proxy returning rows as dicts."""

    __slots__ = ("_cursor",)

    def __init__(self, cursor: psycopg2.extensions.cursor) -> None:
        self._cursor = cursor

    def execute(
        self,
        query: str,
        params: Sequence[Any] | Mapping[str, Any] | None = None,
    ) -> None:
        try:
            self._cursor.execute(query, params)
        except Exception:
            self._cursor.connection.rollback()
            raise

    def fetchone(self) -> dict[str, Any] | None:
        row = self._cursor.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._cursor.fetchall()]

    def fetchmany(self, size: int | None = None) -> list[dict[str, Any]]:
        rows = self._cursor.fetchmany(size) if size is not None else self._cursor.fetchmany()
        return [dict(row) for row in rows]

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def close(self) -> None:
        self._cursor.close()

    def __enter__(self) -> Cursor:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


class Connection:
    """psycopg2 connection wrapper with dict-row cursors."""

    __slots__ = ("_conn",)

    def __init__(self, **connect_kwargs: Any) -> None:
        self._conn = psycopg2.connect(**connect_kwargs)

    def cursor(self) -> Cursor:
        return Cursor(self._conn.cursor(cursor_factory=RealDictCursor))

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()

    @property
    def closed(self) -> int:
        return self._conn.closed

    def __enter__(self) -> Connection:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None:
            self.rollback()
        else:
            self.commit()


def db_connect(database: str | None = None) -> Connection:
    """Return a thread-local PostgreSQL connection (one per thread in Phase 1)."""
    conn: Connection | None = getattr(_thread_local, "connection", None)
    if conn is not None and not conn.closed:
        return conn

    params = get_connection_params()
    if database is not None:
        params["dbname"] = database

    conn = Connection(**params)
    _thread_local.connection = conn
    return conn
