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


def _rollback_psycopg(conn: Any) -> None:
    """Roll back *conn* without raising (closed/broken connections included)."""
    try:
        if conn is None:
            return
        closed = getattr(conn, "closed", 0)
        if closed:
            return
        conn.rollback()
    except Exception:
        return


def current_connection() -> Connection | None:
    """Return this thread's ORM connection, if one is open."""
    conn: Connection | None = getattr(_thread_local, "connection", None)
    if conn is None or conn.closed:
        return None
    return conn


def rollback_open_transaction(cr: Connection | None = None) -> None:
    """End the current transaction on *cr* or this thread's connection.

    Always succeeds from the caller's point of view so ``finally`` blocks can
    close a transaction after a failed request or bootstrap.
    """
    conn = cr if cr is not None else current_connection()
    if conn is None:
        return
    conn.rollback()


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
        "connect_timeout": 10,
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
            _rollback_psycopg(self._cursor.connection)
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

    __slots__ = ("_conn", "_connect_kwargs")

    def __init__(self, **connect_kwargs: Any) -> None:
        self._connect_kwargs = connect_kwargs
        self._connect()

    def _connect(self) -> None:
        self._conn = psycopg2.connect(**self._connect_kwargs)
        with self._conn.cursor() as cursor:
            cursor.execute("SET lock_timeout = '15s'")
            cursor.execute("SET statement_timeout = '300s'")
            cursor.execute("SET idle_in_transaction_session_timeout = '60s'")
        self._conn.commit()

    def cursor(self) -> Cursor:
        try:
            if self._conn.closed:
                self._connect()
            return Cursor(self._conn.cursor(cursor_factory=RealDictCursor))
        except psycopg2.InterfaceError:
            self._connect()
            return Cursor(self._conn.cursor(cursor_factory=RealDictCursor))

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        """Abort the current transaction. Never raises."""
        _rollback_psycopg(self._conn)

    def close(self) -> None:
        _rollback_psycopg(self._conn)
        try:
            self._conn.close()
        except Exception:
            pass

    @property
    def closed(self) -> int:
        try:
            return self._conn.closed
        except Exception:
            return 1

    def __enter__(self) -> Connection:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None:
            self.rollback()
            return
        try:
            self.commit()
        except Exception:
            self.rollback()
            raise


def db_connect(database: str | None = None) -> Connection:
    """Return a thread-local PostgreSQL connection (one per thread in Phase 1)."""
    conn: Connection | None = getattr(_thread_local, "connection", None)
    if conn is not None and not conn.closed:
        return conn
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass

    params = get_connection_params()
    if database is not None:
        params["dbname"] = database

    conn = Connection(**params)
    _thread_local.connection = conn
    return conn


def terminate_stale_backends(
    cr: Connection,
    *,
    min_age_seconds: float = 5.0,
) -> int:
    """Terminate leftover sessions of this DB user that block schema changes.

    Targets other backends that are idle-in-transaction or waiting on a lock
    for at least *min_age_seconds*. Does not touch this connection or other
    database users. Returns how many sessions were terminated.
    """
    try:
        with cr.cursor() as cursor:
            cursor.execute(
                """
                SELECT pid
                FROM pg_stat_activity
                WHERE datname = current_database()
                  AND pid <> pg_backend_pid()
                  AND usename = current_user
                  AND (
                        state IN (
                            'idle in transaction',
                            'idle in transaction (aborted)'
                        )
                     OR (state = 'active' AND wait_event_type = 'Lock')
                  )
                  AND COALESCE(xact_start, query_start, backend_start)
                        < clock_timestamp() - (%s * INTERVAL '1 second')
                """,
                (min_age_seconds,),
            )
            pids = [
                row["pid"]
                for row in cursor.fetchall()
                if row.get("pid") is not None
            ]

        killed = 0
        for pid in pids:
            with cr.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_terminate_backend(%s) AS killed",
                    (pid,),
                )
                row = cursor.fetchone()
                if row and row.get("killed"):
                    killed += 1
        cr.commit()
        return killed
    except Exception:
        rollback_open_transaction(cr)
        raise
