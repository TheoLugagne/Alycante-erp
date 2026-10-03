"""List API domain query parameter."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.http.auth import login_user
from alycante.http.views import ModelListCreateView


class SearchableListView(ModelListCreateView):
    model_name = "project.task"
    fields = ["name", "priority"]
    search_filters = {
        "name": ("name", "ilike"),
        "priority": ("priority", "="),
    }


def _attach_session(request, user_id: int = 1) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


def _list_env(model: MagicMock) -> MagicMock:
    user = MagicMock()
    user.exists.return_value = user
    user.read.return_value = [{"is_active": True}]
    users = MagicMock()
    users.browse.return_value = user
    env = MagicMock()
    env.sudo.return_value = env
    env.__getitem__.side_effect = lambda name: users if name == "core.users" else model
    return env


def _get(path: str, params: dict | None = None):
    model = MagicMock()
    records = MagicMock()
    records.read.return_value = []
    model.search.return_value = records
    request = APIRequestFactory().get(path, params or {})
    _attach_session(request)
    with patch("alycante.http.views.get_env", return_value=_list_env(model)):
        response = SearchableListView.as_view()(request)
    return response, model


def test_list_get_applies_an_allowed_domain() -> None:
    response, model = _get(
        "/api/project/tasks/",
        {"domain": json.dumps([["name", "ilike", "acme"], ["priority", "=", "1"]])},
    )

    assert response.status_code == status.HTTP_200_OK
    model.search.assert_called_once_with(
        [("name", "ilike", "%acme%"), ("priority", "=", "1")],
        order="id desc",
    )


def test_list_get_keeps_like_wildcards_already_present() -> None:
    response, model = _get(
        "/api/project/tasks/",
        {"domain": json.dumps([["name", "ilike", "a_b"], ["name", "ilike", "%acme%"]])},
    )

    assert response.status_code == status.HTTP_200_OK
    model.search.assert_called_once_with(
        [("name", "ilike", "a_b"), ("name", "ilike", "%acme%")],
        order="id desc",
    )


def test_list_get_accepts_any_supported_operator_and_or() -> None:
    equals, equals_model = _get(
        "/api/project/tasks/",
        {"domain": json.dumps([["name", "=", "acme"]])},
    )
    either, either_model = _get(
        "/api/project/tasks/",
        {"domain": json.dumps(["|", ["name", "ilike", "acme"], ["priority", "=", "1"]])},
    )

    assert equals.status_code == status.HTTP_200_OK
    equals_model.search.assert_called_once_with(
        [("name", "=", "acme")],
        order="id desc",
    )
    assert either.status_code == status.HTTP_200_OK
    either_model.search.assert_called_once_with(
        ["|", ("name", "ilike", "%acme%"), ("priority", "=", "1")],
        order="id desc",
    )


def test_list_get_rejects_unknown_field_and_operator() -> None:
    unknown, unknown_model = _get(
        "/api/project/tasks/",
        {"domain": json.dumps([["description", "ilike", "notes"]])},
    )
    mismatch, mismatch_model = _get(
        "/api/project/tasks/",
        {"domain": json.dumps([["name", "child_of", "acme"]])},
    )

    assert unknown.status_code == status.HTTP_400_BAD_REQUEST
    assert "not searchable" in unknown.data["error"]
    unknown_model.search.assert_not_called()
    assert mismatch.status_code == status.HTTP_400_BAD_REQUEST
    assert "not allowed" in mismatch.data["error"]
    mismatch_model.search.assert_not_called()


def test_list_get_rejects_invalid_domain_json() -> None:
    response, model = _get("/api/project/tasks/", {"domain": "not-json"})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    model.search.assert_not_called()


def test_list_get_keeps_query_param_search_without_domain() -> None:
    response, model = _get("/api/project/tasks/", {"name": "acme"})

    assert response.status_code == status.HTTP_200_OK
    model.search.assert_called_once_with(
        [("name", "ilike", "%acme%")],
        order="id desc",
    )


def test_list_get_domain_replaces_query_param_filters() -> None:
    response, model = _get(
        "/api/project/tasks/",
        {
            "domain": json.dumps([["priority", "=", "high"]]),
            "name": "acme",
        },
    )

    assert response.status_code == status.HTTP_200_OK
    model.search.assert_called_once_with(
        [("priority", "=", "high")],
        order="id desc",
    )
