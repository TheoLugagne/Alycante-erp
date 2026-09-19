"""Tests for PostgreSQL connection helpers."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.sql_db import (
    _rollback_psycopg,
    rollback_open_transaction,
    terminate_stale_backends,
)


class _Cursor:
    def __init__(self, owner: "_Conn") -> None:
        self._owner = owner

    def execute(self, query: str, params: Any = None) -> None:
        self._owner.executed.append((query, params))
        self._last = query

    def fetchall(self) -> list[dict[str, int]]:
        return [{"pid": 11}, {"pid": 22}]

    def fetchone(self) -> dict[str, bool]:
        return {"killed": True}

    def __enter__(self) -> _Cursor:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class _Conn:
    def __init__(self) -> None:
        self.executed: list[tuple[str, Any]] = []
        self.commits = 0

    def cursor(self) -> _Cursor:
        return _Cursor(self)

    def commit(self) -> None:
        self.commits += 1


def test_terminate_stale_backends_kills_matching_pids() -> None:
    conn = _Conn()
    killed = terminate_stale_backends(conn, min_age_seconds=5)

    assert killed == 2
    assert conn.commits == 1
    assert "pg_stat_activity" in conn.executed[0][0]
    assert conn.executed[0][1] == (5,)
    terminate_calls = [
        query for query, _ in conn.executed if "pg_terminate_backend" in query
    ]
    assert len(terminate_calls) == 2


def test_rollback_psycopg_never_raises() -> None:
    _rollback_psycopg(None)

    class Closed:
        closed = 1

        def rollback(self) -> None:
            raise AssertionError("closed connections must be skipped")

    _rollback_psycopg(Closed())

    class Broken:
        closed = 0

        def rollback(self) -> None:
            raise RuntimeError("server gone")

    _rollback_psycopg(Broken())


def test_rollback_open_transaction_uses_provided_connection() -> None:
    class Conn:
        closed = 0
        rollbacks = 0

        def rollback(self) -> None:
            self.rollbacks += 1

    conn = Conn()
    rollback_open_transaction(conn)
    assert conn.rollbacks == 1


def test_terminate_stale_backends_rollbacks_on_failure() -> None:
    class Cursor:
        def execute(self, query: str, params: Any = None) -> None:
            raise RuntimeError("db down")

        def __enter__(self) -> Cursor:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    class Conn:
        def __init__(self) -> None:
            self.rollbacks = 0

        def cursor(self) -> Cursor:
            return Cursor()

        def commit(self) -> None:
            raise AssertionError("must not commit after failure")

        def rollback(self) -> None:
            self.rollbacks += 1

        @property
        def closed(self) -> int:
            return 0

    conn = Conn()
    with pytest.raises(RuntimeError, match="db down"):
        terminate_stale_backends(conn)
    assert conn.rollbacks == 1


def test_environment_keeps_mock_cursor() -> None:
    from unittest.mock import MagicMock

    from alycante.orm.environments import Environment

    mock = MagicMock()
    env = Environment(mock, uid=1)
    assert env.cr is mock
    replacement = MagicMock()
    env.cr = replacement
    assert env.cr is replacement


def test_environment_sql_connection_uses_thread_local(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from alycante.orm.environments import Environment
    from alycante.sql_db import Connection as SqlConnection

    live = object()
    monkeypatch.setattr(
        "alycante.sql_db.db_connect",
        lambda database=None: live,
    )
    bound = SqlConnection.__new__(SqlConnection)
    env = Environment(bound, uid=1)
    assert env.cr is live


def test_connection_cursor_reconnects_after_interface_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import psycopg2

    from alycante.sql_db import Connection

    raw_cursors = []

    class RawConn:
        def __init__(self, name: str) -> None:
            self.name = name
            self.closed = 0

        def cursor(self, cursor_factory: Any = None) -> Any:
            raw_cursors.append(self.name)
            if self.name == "first" and raw_cursors.count("first") >= 2:
                raise psycopg2.InterfaceError("connection already closed")
            cursor = MagicMock()
            cursor.execute = MagicMock()
            cursor.__enter__ = lambda inner: inner
            cursor.__exit__ = MagicMock(return_value=None)
            return cursor

        def commit(self) -> None:
            return None

        def rollback(self) -> None:
            return None

        def close(self) -> None:
            self.closed = 1

    created = {"n": 0}

    def fake_connect(**kwargs: Any) -> RawConn:
        created["n"] += 1
        return RawConn("first" if created["n"] == 1 else "second")

    monkeypatch.setattr("alycante.sql_db.psycopg2.connect", fake_connect)
    conn = Connection(host="localhost", dbname="x", user="u")
    conn.cursor()
    assert "second" in raw_cursors
