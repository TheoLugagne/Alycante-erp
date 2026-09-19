"""Tests for core.users password helpers and authentication."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

from django.contrib.auth.hashers import identify_hasher

from alycante.addons.core.models.users import CoreUsers
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset
from alycante.tools.password import hash_password, verify_password


def _make_user_env(
    *,
    stored_password: str,
    is_active: bool = True,
) -> tuple[MagicMock, Recordset]:
    reg = ModelRegistry()

    class Users(Model):
        _name = "core.users"
        _registry = reg

        name = fields.Char(string="Name")
        email = fields.Char(string="Email", required=True, index=True)
        password = fields.Char(string="Password", password=True)
        is_active = fields.Boolean(string="Is Active")
        is_superuser = fields.Boolean(string="Is Superuser")

    Users.check_password = CoreUsers.check_password
    Users._get_stored_password = CoreUsers._get_stored_password
    Users._upgrade_legacy_password = CoreUsers._upgrade_legacy_password
    Users.authenticate = CoreUsers.authenticate

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def __init__(self) -> None:
            self.fetchone_result: dict[str, Any] | None = {
                "password": stored_password,
            }
            self.fetchall_result: list[dict[str, Any]] = [
                {
                    "id": 1,
                    "email": "alice@example.com",
                    "password": stored_password,
                    "is_active": is_active,
                }
            ]

        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, Any] | None:
            return self.fetchone_result

        def fetchall(self) -> list[dict[str, Any]]:
            return self.fetchall_result

    mock_cursor = MockCursor()
    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = mock_cursor
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.su = False
    env.registry = reg
    env.sudo.return_value = env

    def env_getitem(model_name: str) -> Recordset:
        model = reg[model_name]
        return Recordset(env, model)

    env.__getitem__.side_effect = env_getitem

    user = Recordset(env, Users, (1,))
    return env, user


def test_core_users_fields_use_password_and_unique_email() -> None:
    email_field = CoreUsers._fields["email"]
    password_field = CoreUsers._fields["password"]

    assert email_field.required is True
    assert email_field.index is True
    assert email_field.unique is True
    assert any(rule.__class__.__name__ == "UniqueRule" for rule in email_field.rules)
    assert password_field.password is True


def test_check_password_accepts_hashed_password() -> None:
    hashed = hash_password("secret123")
    _env, user = _make_user_env(stored_password=hashed)

    assert user.check_password("secret123")
    assert not user.check_password("wrong")


def test_check_password_accepts_legacy_plain_text() -> None:
    _env, user = _make_user_env(stored_password="legacy")

    assert user.check_password("legacy")
    assert not user.check_password("wrong")


def test_authenticate_returns_user_for_valid_credentials() -> None:
    hashed = hash_password("secret123")
    env, _user = _make_user_env(stored_password=hashed)

    authenticated = CoreUsers.authenticate(env, "alice@example.com", "secret123")

    assert authenticated.ids == (1,)


def test_authenticate_rejects_wrong_password() -> None:
    hashed = hash_password("secret123")
    env, _user = _make_user_env(stored_password=hashed)

    authenticated = CoreUsers.authenticate(env, "alice@example.com", "wrong")

    assert not authenticated


def test_authenticate_rejects_inactive_user() -> None:
    hashed = hash_password("secret123")
    env, _user = _make_user_env(stored_password=hashed, is_active=False)

    authenticated = CoreUsers.authenticate(env, "alice@example.com", "secret123")

    assert not authenticated


def test_authenticate_upgrades_legacy_plain_text_password() -> None:
    env, _user = _make_user_env(stored_password="legacy")

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def __init__(self) -> None:
            self.fetchone_result = {"password": "legacy"}
            self.fetchall_results: list[list[dict[str, Any]]] = [
                [{"id": 1}],
                [{"id": 1, "email": "alice@example.com", "is_active": True}],
            ]
            self.fetchall_index = 0

        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, Any] | None:
            return self.fetchone_result

        def fetchall(self) -> list[dict[str, Any]]:
            result = self.fetchall_results[self.fetchall_index]
            self.fetchall_index += 1
            return result

    mock_cursor = MockCursor()
    env.cr.cursor.return_value.__enter__.return_value = mock_cursor

    authenticated = CoreUsers.authenticate(env, "alice@example.com", "legacy")

    assert authenticated.ids == (1,)
    update_queries = [
        (query, params)
        for query, params in executed
        if query.strip().startswith("UPDATE") and '"password"' in query
    ]
    assert len(update_queries) == 1
    _query, params = update_queries[0]
    assert params is not None
    stored_password = next(
        value for value in params if isinstance(value, str) and value != "legacy"
    )
    identify_hasher(stored_password)
    assert verify_password("legacy", stored_password)


def test_upgrade_plain_text_passwords_rehashes_legacy_rows() -> None:
    hashed = hash_password("already-hashed")
    env, _user = _make_user_env(stored_password=hashed)

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def __init__(self) -> None:
            self.fetchone_results: list[dict[str, Any] | None] = [
                {"password": "legacy"},
                {"password": hashed},
            ]
            self.fetchone_index = 0

        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, Any] | None:
            result = self.fetchone_results[self.fetchone_index]
            self.fetchone_index += 1
            return result

        def fetchall(self) -> list[dict[str, Any]]:
            return [
                {"id": 1, "email": "legacy@example.com", "password": "legacy"},
                {"id": 2, "email": "hashed@example.com", "password": hashed},
            ]

    mock_cursor = MockCursor()
    env.cr.cursor.return_value.__enter__.return_value = mock_cursor

    upgraded = CoreUsers.upgrade_plain_text_passwords(env)

    assert upgraded == 1
    update_queries = [
        (query, params)
        for query, params in executed
        if query.strip().startswith("UPDATE") and '"password"' in query
    ]
    assert len(update_queries) == 1
    _query, params = update_queries[0]
    assert params is not None
    stored_password = next(
        value for value in params if isinstance(value, str) and value != "legacy"
    )
    identify_hasher(stored_password)
    assert verify_password("legacy", stored_password)


def test_upgrade_plain_text_passwords_skips_already_hashed() -> None:
    hashed = hash_password("secret123")
    env, _user = _make_user_env(stored_password=hashed)

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, Any] | None:
            return {"password": hashed}

        def fetchall(self) -> list[dict[str, Any]]:
            return [{"id": 1, "email": "alice@example.com", "password": hashed}]

    env.cr.cursor.return_value.__enter__.return_value = MockCursor()

    upgraded = CoreUsers.upgrade_plain_text_passwords(env)

    assert upgraded == 0
    update_queries = [
        query for query, _params in executed if query.strip().startswith("UPDATE")
    ]
    assert not update_queries


def test_post_upgrade_hook_runs_for_core_module() -> None:
    from alycante.modules.installation import _run_post_upgrade_hooks

    env = MagicMock()
    with patch.object(
        CoreUsers,
        "upgrade_plain_text_passwords",
        return_value=2,
    ) as upgrade:
        _run_post_upgrade_hooks(env, "core")
        upgrade.assert_called_once_with(env)

    with patch.object(CoreUsers, "upgrade_plain_text_passwords") as upgrade:
        _run_post_upgrade_hooks(env, "demo")
        upgrade.assert_not_called()
