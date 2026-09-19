"""Tests for slash command list API filtering."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.addons.document.controllers.slash_commands import SlashCommandListView
from alycante.http.auth import login_user
from alycante.http.binding import _bind_routes_for_addon, _route_path_is_registered
from alycante.http.pages import load_view_registries, page_registry
from alycante.http.registry import route_registry
from alycante.modules.registry import _import_controller_modules


def _recordset(*, rows: list[dict[str, object]] | None = None) -> MagicMock:
    recordset = MagicMock()
    if rows is not None:
        recordset.read.return_value = rows
    return recordset


def _mock_env(recordset: MagicMock) -> MagicMock:
    model = MagicMock()
    model._fields = {
        "title": MagicMock(store=True),
        "description": MagicMock(store=True),
        "keywords": MagicMock(store=True),
        "target_content_type": MagicMock(store=True),
        "action_key": MagicMock(store=True),
        "editor_scope": MagicMock(store=True),
        "sequence": MagicMock(store=True),
        "active": MagicMock(store=True),
    }
    model.search.return_value = recordset
    users = MagicMock()
    user = MagicMock()
    user.exists.return_value = user
    user.read.return_value = [{"is_active": True}]
    users.browse.return_value = user
    env = MagicMock()
    env.__getitem__.side_effect = (
        lambda name: users if name == "core.users" else model
    )
    env.sudo.return_value = env
    return env


def _attach_session(request, user_id: int = 1) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


def test_slash_command_list_filters_active_and_matching_content_type() -> None:
    recordset = _recordset(
        rows=[
            {
                "sequence": 10,
                "title": "Heading 1",
                "description": "Large section heading",
                "keywords": "h1",
                "target_content_type": "all",
                "action_key": "heading_1",
                "active": True,
            }
        ]
    )
    env = _mock_env(recordset)
    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"target_content_type": "html"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=env):
        response = SlashCommandListView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    env["document.slash.command"].search.assert_called_once_with(
        [
            ("active", "=", True),
            ("target_content_type", "in", ["html", "all"]),
            ("editor_scope", "=", "document"),
        ],
        order="sequence asc, id asc",
    )


@pytest.mark.parametrize("content_type", ["html", "markdown", "text"])
def test_slash_command_list_includes_universal_commands(content_type: str) -> None:
    recordset = _recordset(rows=[])
    env = _mock_env(recordset)
    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"target_content_type": content_type},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=env):
        SlashCommandListView.as_view()(request)

    domain = env["document.slash.command"].search.call_args[0][0]
    assert ("active", "=", True) in domain
    assert ("target_content_type", "in", [content_type, "all"]) in domain
    assert ("editor_scope", "=", "document") in domain


def test_slash_command_list_all_content_type_matches_only_universal() -> None:
    recordset = _recordset(rows=[])
    env = _mock_env(recordset)
    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"target_content_type": "all"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=env):
        SlashCommandListView.as_view()(request)

    domain = env["document.slash.command"].search.call_args[0][0]
    assert ("target_content_type", "in", ["all", "all"]) in domain


def test_slash_command_list_without_content_type_keeps_admin_search() -> None:
    recordset = _recordset(rows=[])
    env = _mock_env(recordset)
    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"title": "Heading"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=env):
        SlashCommandListView.as_view()(request)

    domain = env["document.slash.command"].search.call_args[0][0]
    assert domain == [("title", "ilike", "%Heading%")]
    assert ("active", "=", True) not in domain


def test_slash_command_list_workspace_scope_includes_workspace_commands() -> None:
    recordset = _recordset(rows=[])
    env = _mock_env(recordset)
    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"target_content_type": "markdown", "editor_scope": "workspace"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=env):
        SlashCommandListView.as_view()(request)

    domain = env["document.slash.command"].search.call_args[0][0]
    assert ("active", "=", True) in domain
    assert ("target_content_type", "in", ["markdown", "all"]) in domain
    assert ("editor_scope", "=", "document") not in domain


def test_slash_command_list_document_scope_excludes_legacy_workspace_commands() -> None:
    recordset = _recordset(
        rows=[
            {
                "sequence": 10,
                "title": "Heading 1",
                "description": "Large section heading",
                "keywords": "h1",
                "target_content_type": "all",
                "action_key": "heading_1",
                "editor_scope": "document",
                "active": True,
            },
            {
                "sequence": 130,
                "title": "Page link",
                "description": "Insert a wikilink to another page",
                "keywords": "wikilink",
                "target_content_type": "all",
                "action_key": "wikilink",
                "editor_scope": "document",
                "active": True,
            },
        ]
    )
    env = _mock_env(recordset)
    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"target_content_type": "markdown", "editor_scope": "document"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=env):
        response = SlashCommandListView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    assert [row["action_key"] for row in response.data] == ["heading_1"]


def test_slash_command_list_rejects_invalid_editor_scope() -> None:
    import django

    django.setup()

    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"target_content_type": "html", "editor_scope": "invalid"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_mock_env(_recordset())):
        response = SlashCommandListView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "editor_scope" in response.data["error"]


def test_slash_command_list_rejects_invalid_content_type() -> None:
    import django

    django.setup()

    request = APIRequestFactory().get(
        "/api/document/slash/commands/",
        {"target_content_type": "pdf"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_mock_env(_recordset())):
        response = SlashCommandListView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "target_content_type" in response.data["error"]


def test_controller_route_prevents_duplicate_bound_list_route() -> None:
    route_registry.clear()
    _import_controller_modules("document")

    assert _route_path_is_registered("/api/document/slash/commands/")

    page_registry.clear()
    load_view_registries(["document"])
    page = page_registry.get("document.slash.command.list")
    assert page.api_route == "/api/document/slash/commands/"

    _bind_routes_for_addon("document")
    list_routes = [
        route
        for route in route_registry.items()
        if route.path == "document/slash/commands/"
    ]
    assert len(list_routes) == 1
    assert list_routes[0].view.__name__ == "SlashCommandListView"
