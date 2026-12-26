"""Tests for auth HTTP endpoints (register, login, logout, profile)."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework.test import APIRequestFactory

from alycante.addons.core.controllers.auth import (
    AuthLoginView,
    AuthLogoutView,
    AuthMeView,
    AuthRegisterView,
)
from alycante.exceptions import ValidationError
from alycante.http.auth import SESSION_USER_KEY, login_user


def _attach_session(request: Any) -> None:
    request.session = SessionStore()


def _profile(user_id: int = 1) -> dict[str, Any]:
    return {
        "id": user_id,
        "name": "Alice",
        "email": "alice@example.com",
        "is_active": True,
        "is_superuser": False,
        "group_ids": [],
    }


def _empty_recordset() -> MagicMock:
    recordset = MagicMock()
    recordset.__bool__.return_value = False
    return recordset


def _non_empty_recordset() -> MagicMock:
    recordset = MagicMock()
    recordset.__bool__.return_value = True
    return recordset


def _mock_user(*, user_id: int = 1, profile: dict[str, Any] | None = None) -> MagicMock:
    user = MagicMock()
    user.id = user_id
    profile_data = profile or _profile(user_id)
    user.read.side_effect = lambda fields: (
        [{"is_active": True}] if fields == ["is_active"] else [profile_data]
    )
    return user


def _mock_users_model(
    *,
    existing_email: bool = False,
    created_user: MagicMock | None = None,
) -> MagicMock:
    users = MagicMock()
    users.search.return_value = (
        _non_empty_recordset() if existing_email else _empty_recordset()
    )
    if created_user is not None:
        users.create.return_value = created_user
    return users


@pytest.fixture
def api_factory() -> APIRequestFactory:
    return APIRequestFactory()


def _patch_env(env: MagicMock, *, registration: bool = True):
    """Return a context manager patching get_env in auth and view modules."""
    from contextlib import contextmanager

    @contextmanager
    def _ctx():
        env.sudo.return_value = env
        with (
            patch(
                "alycante.addons.core.controllers.auth.get_env",
                return_value=env,
            ),
            patch("alycante.http.views.get_env", return_value=env),
            patch(
                "alycante.addons.core.controllers.auth.CoreParameters"
                "._registration_allowed",
                return_value=registration,
            ),
        ):
            yield

    return _ctx()


def test_register_creates_user_and_logs_in(api_factory: APIRequestFactory) -> None:
    created = _mock_user()
    env = MagicMock()
    users = _mock_users_model(created_user=created)
    internal = MagicMock()
    internal.id = 3
    groups = MagicMock()
    groups.search.return_value = internal
    env.__getitem__.side_effect = lambda key: users if key == "core.users" else groups

    request = api_factory.post(
        "/api/auth/register/",
        {
            "name": "Alice",
            "email": "alice@example.com",
            "password": "secret123",
        },
        format="json",
    )
    _attach_session(request)

    with _patch_env(env):
        response = AuthRegisterView.as_view()(request)

    assert response.status_code == 201
    assert response.data == _profile()
    assert request.session[SESSION_USER_KEY] == 1
    users.create.assert_called_once()
    created.write.assert_called_once_with({"groups": [3]})
    groups.search.assert_called_once_with([("name", "=", "Internal")], limit=1)


def test_register_is_forbidden_when_disabled(api_factory: APIRequestFactory) -> None:
    env = MagicMock()
    users = _mock_users_model()
    env.__getitem__.side_effect = lambda key: users
    request = api_factory.post(
        "/api/auth/register/",
        {"name": "Alice", "email": "alice@example.com", "password": "secret123"},
        format="json",
    )
    _attach_session(request)

    with _patch_env(env, registration=False):
        response = AuthRegisterView.as_view()(request)

    assert response.status_code == 403
    users.create.assert_not_called()
    assert SESSION_USER_KEY not in request.session


def test_register_rejects_duplicate_email(api_factory: APIRequestFactory) -> None:
    env = MagicMock()
    users = _mock_users_model(existing_email=True)
    env.__getitem__.side_effect = lambda key: users if key == "core.users" else MagicMock()

    request = api_factory.post(
        "/api/auth/register/",
        {
            "name": "Alice",
            "email": "alice@example.com",
            "password": "secret123",
        },
        format="json",
    )
    _attach_session(request)

    with _patch_env(env):
        response = AuthRegisterView.as_view()(request)

    assert response.status_code == 400
    assert "already exists" in response.data["error"]


def test_register_rejects_short_password(api_factory: APIRequestFactory) -> None:
    request = api_factory.post(
        "/api/auth/register/",
        {
            "name": "Alice",
            "email": "alice@example.com",
            "password": "short",
        },
        format="json",
    )
    _attach_session(request)

    with _patch_env(MagicMock()):
        response = AuthRegisterView.as_view()(request)

    assert response.status_code == 400
    assert "at least" in response.data["error"]


def test_login_sets_session_for_valid_credentials(api_factory: APIRequestFactory) -> None:
    user = _mock_user()
    env = MagicMock()
    request = api_factory.post(
        "/api/auth/login/",
        {"email": "alice@example.com", "password": "secret123"},
        format="json",
    )
    _attach_session(request)

    with (
        _patch_env(env),
        patch(
            "alycante.addons.core.controllers.auth.CoreUsers.authenticate",
            return_value=user,
        ),
    ):
        response = AuthLoginView.as_view()(request)

    assert response.status_code == 200
    assert response.data == _profile()
    assert request.session[SESSION_USER_KEY] == 1


def test_login_rejects_invalid_credentials(api_factory: APIRequestFactory) -> None:
    env = MagicMock()
    empty = _empty_recordset()
    request = api_factory.post(
        "/api/auth/login/",
        {"email": "alice@example.com", "password": "wrong"},
        format="json",
    )
    _attach_session(request)

    with (
        _patch_env(env),
        patch(
            "alycante.addons.core.controllers.auth.CoreUsers.authenticate",
            return_value=empty,
        ),
    ):
        response = AuthLoginView.as_view()(request)

    assert response.status_code == 401
    assert SESSION_USER_KEY not in request.session


def test_logout_clears_session(api_factory: APIRequestFactory) -> None:
    request = api_factory.post("/api/auth/logout/", format="json")
    _attach_session(request)
    login_user(request, 5)

    response = AuthLogoutView.as_view()(request)

    assert response.status_code == 200
    assert SESSION_USER_KEY not in request.session


def test_me_get_returns_profile_for_authenticated_user(
    api_factory: APIRequestFactory,
) -> None:
    user = _mock_user()
    env = MagicMock()
    env.__getitem__.return_value.browse.return_value.exists.return_value = user

    request = api_factory.get("/api/auth/me/")
    _attach_session(request)
    login_user(request, 1)

    with _patch_env(env):
        response = AuthMeView.as_view()(request)

    assert response.status_code == 200
    assert response.data == _profile()


def test_me_get_returns_401_without_session(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/auth/me/")
    _attach_session(request)

    response = AuthMeView.as_view()(request)

    assert response.status_code == 401


def test_me_patch_updates_profile(api_factory: APIRequestFactory) -> None:
    user = _mock_user()
    updated_profile = {
        **_profile(),
        "name": "Alicia",
        "email": "alicia@example.com",
    }
    user.read.side_effect = [
        [{"is_active": True}],
        [updated_profile],
    ]
    env = MagicMock()
    env.__getitem__.return_value.browse.return_value.exists.return_value = user

    request = api_factory.patch(
        "/api/auth/me/",
        {"name": "Alicia", "email": "alicia@example.com"},
        format="json",
    )
    _attach_session(request)
    login_user(request, 1)

    with _patch_env(env):
        response = AuthMeView.as_view()(request)

    assert response.status_code == 200
    assert response.data == updated_profile
    user.write.assert_called_once_with(
        {"name": "Alicia", "email": "alicia@example.com"},
    )


def test_me_patch_skips_empty_password(api_factory: APIRequestFactory) -> None:
    user = _mock_user()
    env = MagicMock()
    env.__getitem__.return_value.browse.return_value.exists.return_value = user

    request = api_factory.patch(
        "/api/auth/me/",
        {"name": "Alicia", "password": ""},
        format="json",
    )
    _attach_session(request)
    login_user(request, 1)

    with _patch_env(env):
        response = AuthMeView.as_view()(request)

    assert response.status_code == 200
    user.write.assert_called_once_with({"name": "Alicia"})


def test_register_returns_validation_error_from_orm(
    api_factory: APIRequestFactory,
) -> None:
    env = MagicMock()
    users = _mock_users_model()
    users.create.side_effect = ValidationError("Invalid email.")
    env.__getitem__.side_effect = lambda key: users if key == "core.users" else MagicMock()

    request = api_factory.post(
        "/api/auth/register/",
        {
            "name": "Alice",
            "email": "alice@example.com",
            "password": "secret123",
        },
        format="json",
    )
    _attach_session(request)

    with _patch_env(env):
        response = AuthRegisterView.as_view()(request)

    assert response.status_code == 400
    assert response.data["error"] == "Invalid email."
