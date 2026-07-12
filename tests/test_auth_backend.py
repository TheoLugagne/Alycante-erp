"""Tests for session auth helpers, request-scoped env uid, and auth view bases."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.http import HttpResponse
from django.test import RequestFactory
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from alycante.http.auth import (
    SESSION_USER_KEY,
    env_for_uid,
    get_authenticated_env,
    get_request_uid,
    login_user,
    logout_user,
)
from alycante.http.request_context import get_current_request, set_current_request
from alycante.http.views import AuthenticatedAPIView, SuperuserAPIView
from alycante.orm.environments import Environment


def _attach_session(request) -> None:
    request.session = SessionStore()


@pytest.fixture
def django_request() -> Any:
    request = RequestFactory().get("/api/auth/me/")
    _attach_session(request)
    return request


def test_login_and_get_request_uid(django_request) -> None:
    assert get_request_uid(django_request) is None

    login_user(django_request, 42)
    assert django_request.session[SESSION_USER_KEY] == 42
    assert get_request_uid(django_request) == 42


def test_logout_user_clears_session(django_request) -> None:
    login_user(django_request, 7)
    logout_user(django_request)
    assert SESSION_USER_KEY not in django_request.session
    assert get_request_uid(django_request) is None


def test_get_request_uid_rejects_invalid_values(django_request) -> None:
    django_request.session[SESSION_USER_KEY] = "not-a-number"
    assert get_request_uid(django_request) is None

    django_request.session[SESSION_USER_KEY] = 0
    assert get_request_uid(django_request) is None


def test_env_for_uid_returns_sudo_env() -> None:
    base = MagicMock(spec=Environment)
    scoped = MagicMock(spec=Environment)
    base.sudo.return_value = scoped

    assert env_for_uid(base, None) is base
    assert env_for_uid(base, 5) is scoped
    base.sudo.assert_called_once_with(5)


def test_get_authenticated_env_uses_session_uid(django_request) -> None:
    base = MagicMock(spec=Environment)
    scoped = MagicMock(spec=Environment)
    base.sudo.return_value = scoped
    login_user(django_request, 9)

    with patch("api.alycante.get_base_env", return_value=base):
        assert get_authenticated_env(django_request) is scoped
    base.sudo.assert_called_once_with(9)


def test_request_context_is_cleared() -> None:
    request = RequestFactory().get("/")
    set_current_request(request)
    assert get_current_request() is request
    set_current_request(None)
    assert get_current_request() is None


def test_get_env_uses_request_uid_from_session() -> None:
    from api.alycante import get_env

    base = MagicMock(spec=Environment)
    base.uid = 1
    scoped = MagicMock(spec=Environment)
    scoped.uid = 8
    base.sudo.return_value = scoped

    request = RequestFactory().get("/api/demo/contacts/")
    _attach_session(request)
    login_user(request, 8)

    with patch("api.alycante.get_base_env", return_value=base):
        set_current_request(request)
        try:
            assert get_env() is scoped
            base.sudo.assert_called_once_with(8)
        finally:
            set_current_request(None)


def test_get_env_without_request_returns_base_env() -> None:
    from api.alycante import get_env

    base = MagicMock(spec=Environment)
    with patch("api.alycante.get_base_env", return_value=base):
        set_current_request(None)
        assert get_env() is base
        base.sudo.assert_not_called()


class _ProbeAuthenticatedView(AuthenticatedAPIView):
    def get(self, request: Request) -> HttpResponse:
        return HttpResponse("ok")


class _ProbeSuperuserView(SuperuserAPIView):
    def get(self, request: Request) -> HttpResponse:
        return HttpResponse("ok")


def _mock_user_env(
    *,
    exists: bool = True,
    is_active: bool = True,
    is_superuser: bool = False,
) -> MagicMock:
    env = MagicMock()
    user = MagicMock()
    user.exists.return_value = user if exists else None
    if exists:
        user.read.return_value = [
            {"is_active": is_active, "is_superuser": is_superuser},
        ]
    env.__getitem__.return_value.browse.return_value = user
    return env


def test_authenticated_view_returns_401_without_session() -> None:
    request = APIRequestFactory().get("/api/auth/me/")
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_mock_user_env()):
        response = _ProbeAuthenticatedView.as_view()(request)

    assert response.status_code == 401


def test_authenticated_view_returns_401_for_inactive_user() -> None:
    request = APIRequestFactory().get("/api/auth/me/")
    _attach_session(request)
    login_user(request, 3)

    with patch(
        "alycante.http.views.get_env",
        return_value=_mock_user_env(is_active=False),
    ):
        response = _ProbeAuthenticatedView.as_view()(request)

    assert response.status_code == 401


def test_authenticated_view_allows_active_user() -> None:
    request = APIRequestFactory().get("/api/auth/me/")
    _attach_session(request)
    login_user(request, 3)

    with patch(
        "alycante.http.views.get_env",
        return_value=_mock_user_env(is_active=True),
    ):
        response = _ProbeAuthenticatedView.as_view()(request)

    assert response.status_code == 200
    assert response.content == b"ok"


def test_superuser_view_returns_403_for_non_superuser() -> None:
    request = APIRequestFactory().get("/api/core/users/")
    _attach_session(request)
    login_user(request, 1)

    with patch(
        "alycante.http.views.get_env",
        return_value=_mock_user_env(is_active=True, is_superuser=False),
    ):
        response = _ProbeSuperuserView.as_view()(request)

    assert response.status_code == 403


def test_superuser_view_allows_superuser() -> None:
    request = APIRequestFactory().get("/api/core/users/")
    _attach_session(request)
    login_user(request, 1)

    with patch(
        "alycante.http.views.get_env",
        return_value=_mock_user_env(is_active=True, is_superuser=True),
    ):
        response = _ProbeSuperuserView.as_view()(request)

    assert response.status_code == 200
    assert response.content == b"ok"
