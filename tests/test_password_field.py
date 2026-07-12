"""Tests for Char fields with password=True."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest
from django.contrib.auth.hashers import identify_hasher

from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset
from alycante.tools.password import hash_password, verify_password


def test_hash_password_hashes_plain_text() -> None:
    hashed = hash_password("secret")
    identify_hasher(hashed)
    assert hashed != "secret"
    assert verify_password("secret", hashed)


def test_hash_password_preserves_existing_hash() -> None:
    hashed = hash_password("secret")
    assert hash_password(hashed) == hashed


def test_verify_password_rejects_wrong_plain_text() -> None:
    hashed = hash_password("secret")
    assert not verify_password("wrong", hashed)


def test_verify_password_supports_legacy_plain_text() -> None:
    assert verify_password("legacy", "legacy")
    assert not verify_password("wrong", "legacy")


def test_char_password_convert_to_column_hashes_plain_text() -> None:
    field = fields.Char(password=True)
    hashed = field.convert_to_column("secret")
    assert hashed is not None
    identify_hasher(hashed)
    assert hashed != "secret"


def test_char_password_convert_to_column_preserves_hash() -> None:
    field = fields.Char(password=True)
    hashed = hash_password("secret")
    assert field.convert_to_column(hashed) == hashed


def test_char_password_convert_to_record_always_returns_none() -> None:
    field = fields.Char(password=True)
    assert field.convert_to_record("pbkdf2_sha256$...") is None
    assert field.convert_to_record(None) is None


def test_char_password_copy_propagates_password_flag() -> None:
    field = fields.Char(password=True, max_length=128)
    copied = field.copy()
    assert copied.password is True
    assert copied.max_length == 128


def test_create_hashes_password_on_write() -> None:
    reg = ModelRegistry()

    class User(Model):
        _name = "test.user"
        _registry = reg

        email = fields.Char(required=True)
        password = fields.Char(password=True)

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, int]:
            return {"id": 1}

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1

    recordset = Recordset(env, User)
    recordset.create({"email": "alice@example.com", "password": "secret123"})

    assert len(executed) == 1
    _query, params = executed[0]
    assert params is not None
    password_index = list(params).index("alice@example.com") + 1
    stored_password = params[password_index]
    identify_hasher(stored_password)
    assert stored_password != "secret123"
    assert verify_password("secret123", stored_password)


def test_write_skips_empty_password() -> None:
    reg = ModelRegistry()

    class User(Model):
        _name = "test.user"
        _registry = reg

        email = fields.Char(required=True)
        password = fields.Char(password=True)

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, int]:
            return {"id": 1}

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1

    recordset = Recordset(env, User, [1])
    recordset.write({"email": "bob@example.com", "password": ""})

    assert len(executed) == 1
    query, params = executed[0]
    assert '"password"' not in query
    assert '"email"' in query
    assert params is not None
    assert "bob@example.com" in params


def test_read_never_returns_password_hash() -> None:
    reg = ModelRegistry()

    class User(Model):
        _name = "test.user"
        _registry = reg

        email = fields.Char(required=True)
        password = fields.Char(password=True)

    hashed = hash_password("secret123")

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            self.query = query
            self.params = params

        def fetchall(self) -> list[dict[str, Any]]:
            return [{"id": 1, "email": "alice@example.com", "password": hashed}]

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1

    recordset = Recordset(env, User, [1])
    rows = recordset.read(["email", "password"])

    assert len(rows) == 1
    assert rows[0]["email"] == "alice@example.com"
    assert rows[0]["password"] is None


def test_metadata_exposes_password_flag() -> None:
    reg = ModelRegistry()

    class User(Model):
        _name = "test.user"
        _registry = reg

        email = fields.Char(required=True)
        password = fields.Char(password=True)

    from alycante.http.metadata import introspect_model_fields

    metadata = {field["name"]: field for field in introspect_model_fields(User)}
    assert metadata["email"].get("password") is None
    assert metadata["password"]["password"] is True
