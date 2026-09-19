"""Tests for bulk unlink API on list pages."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.http.auth import login_user
from alycante.http.binding import _bind_routes_for_addon
from alycante.http.pages import load_view_registries, page_registry
from alycante.http.registry import route_registry
from alycante.http.views import ModelUnlinkView


def _recordset(ids: list[int]) -> MagicMock:
    recordset = MagicMock()
    recordset._ids = tuple(ids)
    return recordset


def _attach_session(request, user_id: int = 1) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


def _auth_users() -> MagicMock:
    user = MagicMock()
    user.exists.return_value = user
    user.read.return_value = [{"is_active": True}]
    users = MagicMock()
    users.browse.return_value = user
    return users


def _mock_unlink_env(*, existing_ids: list[int]) -> MagicMock:
    env = MagicMock()
    Model = MagicMock()
    browsed = _recordset([])
    existing = _recordset(existing_ids)
    existing.unlink.return_value = True
    browsed.exists.return_value = existing
    Model.browse.return_value = browsed
    users = _auth_users()
    env.__getitem__.side_effect = lambda name: users if name == "core.users" else Model
    env.sudo.return_value = env
    return env


class DemoContactUnlinkView(ModelUnlinkView):
    model_name = "demo.contact"


def test_unlink_success() -> None:
    request = APIRequestFactory().post(
        "/api/demo/contacts/unlink/",
        {"ids": [1, 2]},
        format="json",
    )
    _attach_session(request)

    with patch(
        "alycante.http.views.get_env",
        return_value=_mock_unlink_env(existing_ids=[1, 2]),
    ):
        response = DemoContactUnlinkView.as_view()(request)

    assert response.status_code == status.HTTP_204_NO_CONTENT


def test_unlink_rejects_missing_ids_list() -> None:
    request = APIRequestFactory().post(
        "/api/demo/contacts/unlink/",
        {"ids": "1,2"},
        format="json",
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_mock_unlink_env(existing_ids=[1])):
        response = DemoContactUnlinkView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data == {"error": "Request body must include an 'ids' list."}


def test_unlink_rejects_empty_ids() -> None:
    request = APIRequestFactory().post(
        "/api/demo/contacts/unlink/",
        {"ids": []},
        format="json",
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_mock_unlink_env(existing_ids=[1])):
        response = DemoContactUnlinkView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data == {"error": "Request body must include at least one id."}


@pytest.mark.parametrize("payload", [{"ids": ["a"]}, {"ids": [1, "two"]}])
def test_unlink_rejects_non_integer_ids(payload: dict[str, object]) -> None:
    request = APIRequestFactory().post(
        "/api/demo/contacts/unlink/",
        payload,
        format="json",
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_mock_unlink_env(existing_ids=[1])):
        response = DemoContactUnlinkView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data == {"error": "Each id in 'ids' must be an integer."}


def test_unlink_returns_404_for_missing_records() -> None:
    request = APIRequestFactory().post(
        "/api/demo/contacts/unlink/",
        {"ids": [1, 99]},
        format="json",
    )
    _attach_session(request)

    with patch(
        "alycante.http.views.get_env",
        return_value=_mock_unlink_env(existing_ids=[1]),
    ):
        response = DemoContactUnlinkView.as_view()(request)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "99" in response.data["error"]
    assert "demo.contact" in response.data["error"]


def test_bind_routes_for_addon_registers_unlink_route_for_list_pages() -> None:
    page_registry.clear()
    route_registry.clear()
    load_view_registries(["demo"])
    _bind_routes_for_addon("demo")

    route = route_registry.get("demo.contact.list.unlink")
    assert route.path == "demo/contacts/unlink/"
    assert route.methods == ("POST",)
    assert issubclass(route.view, ModelUnlinkView)
    assert route.view.model_name == "demo.contact"
