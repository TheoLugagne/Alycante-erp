"""Tests for workspace custom HTTP endpoints."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.addons.workspace.controllers.workspace_api import (
    WorkspaceBacklinksView,
    WorkspaceConvertView,
    WorkspaceCreatePageView,
    WorkspaceDuplicateView,
    WorkspaceEmbeddedRecordsView,
    WorkspaceFavoriteView,
    WorkspaceGraphView,
    WorkspaceMoveView,
    WorkspacePageViewView,
    WorkspacePropertiesView,
    WorkspaceSidebarView,
    WorkspaceTemplatesView,
    WorkspaceTreeView,
    _build_tree,
    _html_to_markdown,
    _markdown_to_html,
)
from alycante.http.auth import login_user
from alycante.http.registry import route_registry
from alycante.modules.registry import _import_controller_modules


def _attach_session(request: Any, user_id: int = 1) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


def _recordset(*, ids: list[int] | None = None, rows: list[dict[str, Any]] | None = None) -> MagicMock:
    recordset = MagicMock()
    recordset._ids = tuple(ids or [])
    recordset.__bool__.return_value = bool(ids)
    recordset.id = ids[0] if ids else None
    if rows is not None:
        recordset.read.return_value = rows
    return recordset


def _mock_active_user(user_id: int = 1) -> MagicMock:
    user = MagicMock()
    user.id = user_id
    user.read.side_effect = lambda fields: (
        [{"is_active": True}] if fields == ["is_active"] else [{"id": user_id}]
    )
    user.exists.return_value = user
    return user


def _env(models: dict[str, MagicMock], *, user_id: int = 1, registry: dict[str, Any] | None = None) -> MagicMock:
    users = MagicMock()
    users.browse.return_value = _mock_active_user(user_id)
    all_models = {"core.users": users, **models}
    env = MagicMock()
    env.__getitem__.side_effect = lambda name: all_models[name]
    env.sudo.return_value = env
    if registry is not None:
        env.registry = registry
    return env


def _chainable_search(recordset: MagicMock) -> MagicMock:
    recordset.search.return_value = recordset
    return recordset


@contextmanager
def _patch_env(env: MagicMock) -> Iterator[None]:
    with (
        patch("alycante.addons.workspace.controllers.workspace_api.get_env", return_value=env),
        patch("alycante.http.views.get_env", return_value=env),
    ):
        yield


@pytest.fixture
def api_factory() -> APIRequestFactory:
    return APIRequestFactory()


def test_build_tree_groups_children_and_sorts_by_sequence() -> None:
    tree = _build_tree(
        [
            {"id": 1, "name": "Root", "icon": "📄", "parent_id": None, "sequence": 10},
            {"id": 2, "name": "Child B", "icon": None, "parent_id": 1, "sequence": 20},
            {"id": 3, "name": "Child A", "icon": None, "parent_id": 1, "sequence": 5},
        ]
    )

    assert len(tree) == 1
    assert tree[0]["id"] == 1
    assert [child["id"] for child in tree[0]["children"]] == [3, 2]


def test_markdown_to_html_converts_headings_and_paragraphs() -> None:
    converted = _markdown_to_html("# Title\n\nHello\nworld")
    assert converted == "<h1>Title</h1><p>Hello<br>world</p>"


def test_html_to_markdown_converts_basic_tags() -> None:
    converted = _html_to_markdown("<h1>Title</h1><p>Hello</p>")
    assert converted == "# Title\n\nHello"


def test_tree_view_returns_hierarchical_payload(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/workspace/workspaces/1/tree/")
    _attach_session(request)

    workspace = _recordset(ids=[1])
    pages = _chainable_search(_recordset(ids=[1, 2]))
    pages.read.return_value = [
        {"id": 1, "name": "Root", "icon": None, "parent_id": None, "sequence": 10},
        {"id": 2, "name": "Child", "icon": None, "parent_id": 1, "sequence": 10},
    ]

    env = _env(
        {
            "workspace.workspace": MagicMock(browse=MagicMock(return_value=workspace)),
            "document.document": pages,
        }
    )

    with _patch_env(env):
        response = WorkspaceTreeView.as_view()(request, workspace_id=1)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["tree"][0]["children"][0]["id"] == 2


def test_graph_view_filters_edges_to_workspace_pages(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/workspace/workspaces/1/graph/")
    _attach_session(request)

    workspace = _recordset(ids=[1])
    pages = _chainable_search(_recordset(ids=[1, 2]))
    pages.read.return_value = [
        {"id": 1, "name": "A", "icon": None, "parent_id": None},
        {"id": 2, "name": "B", "icon": None, "parent_id": 1},
    ]

    links = _chainable_search(_recordset(ids=[10, 11]))
    links.read.return_value = [
        {"source_id": 1, "target_id": 2, "link_type": "wikilink"},
        {"source_id": 2, "target_id": 99, "link_type": "wikilink"},
    ]

    workspace.exists.return_value = workspace

    env = _env(
        {
            "workspace.workspace": MagicMock(browse=MagicMock(return_value=workspace)),
            "document.document": pages,
            "workspace.link": links,
        }
    )

    with _patch_env(env):
        response = WorkspaceGraphView.as_view()(request, workspace_id=1)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["edges"] == [
        {"source": 1, "target": 2, "link_type": "wikilink"}
    ]


def test_sidebar_view_returns_tree_favorites_and_recents(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/workspace/workspaces/1/sidebar/")
    _attach_session(request, user_id=7)

    workspace = _recordset(ids=[1])
    pages = _chainable_search(_recordset(ids=[1, 2]))
    pages.read.return_value = [
        {"id": 1, "name": "Root", "icon": "📄", "parent_id": None, "sequence": 10},
        {"id": 2, "name": "Child", "icon": None, "parent_id": 1, "sequence": 10},
    ]

    favorites = _recordset(ids=[5])
    favorites.read.return_value = [{"document_id": 2}]
    Favorite = MagicMock()
    Favorite.search.return_value = favorites

    recents = _recordset(ids=[8])
    recents.read.return_value = [{"document_id": 1, "last_viewed": "2026-07-23T10:00:00"}]
    PageView = MagicMock()
    PageView.search.return_value = recents

    workspace.exists.return_value = workspace

    env = _env(
        {
            "workspace.workspace": MagicMock(browse=MagicMock(return_value=workspace)),
            "document.document": pages,
            "workspace.favorite": Favorite,
            "workspace.page.view": PageView,
        },
        user_id=7,
    )

    with _patch_env(env):
        response = WorkspaceSidebarView.as_view()(request, workspace_id=1)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["favorites"] == [
        {"id": 2, "name": "Child", "icon": None, "parent_id": 1}
    ]
    assert response.data["recents"][0]["id"] == 1
    assert response.data["can_manage"] is True


def test_templates_view_returns_workspace_templates(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/workspace/workspaces/1/templates/")
    _attach_session(request)

    workspace = _recordset(ids=[1])
    workspace.exists.return_value = workspace

    templates = _chainable_search(_recordset(ids=[3, 4]))
    templates.read.return_value = [
        {
            "id": 3,
            "name": "Meeting notes",
            "description": "Agenda + notes",
            "is_default": True,
            "is_global": False,
        },
        {
            "id": 4,
            "name": "Project brief",
            "description": None,
            "is_default": False,
            "is_global": False,
        },
    ]
    Template = MagicMock()
    Template.search.return_value = templates

    env = _env(
        {
            "workspace.workspace": MagicMock(browse=MagicMock(return_value=workspace)),
            "workspace.template": Template,
        }
    )

    with _patch_env(env):
        response = WorkspaceTemplatesView.as_view()(request, workspace_id=1)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["templates"] == [
        {
            "id": 3,
            "name": "Meeting notes",
            "description": "Agenda + notes",
            "is_default": True,
            "is_global": False,
        },
        {
            "id": 4,
            "name": "Project brief",
            "description": None,
            "is_default": False,
            "is_global": False,
        },
    ]
    Template.search.assert_called_once_with(
        [
            "|",
            ("workspace_id", "=", 1),
            ("is_global", "=", True),
        ],
        order="is_default desc, is_global desc, name asc, id asc",
    )


def test_backlinks_view_returns_source_pages(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/workspace/documents/2/backlinks/")
    _attach_session(request)

    document = _recordset(ids=[2])
    links = _recordset(ids=[1])
    links.read.return_value = [{"source_id": 1, "link_type": "wikilink"}]
    sources = _recordset(ids=[1])
    sources.read.return_value = [
        {"id": 1, "name": "Source", "icon": None, "workspace_id": 3}
    ]

    document.exists.return_value = document
    sources.exists.return_value = sources

    env = _env(
        {
            "document.document": MagicMock(
                browse=MagicMock(
                    side_effect=lambda doc_id: document if doc_id == 2 else sources
                )
            ),
            "workspace.link": MagicMock(search=MagicMock(return_value=links)),
        }
    )

    with _patch_env(env):
        response = WorkspaceBacklinksView.as_view()(request, document_id=2)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["backlinks"][0]["id"] == 1


def test_properties_get_returns_definitions_and_values(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/workspace/documents/5/properties/")
    _attach_session(request)

    document = _recordset(ids=[5])
    document.read.return_value = [{"workspace_id": 1}]

    definitions = _recordset(ids=[11, 12])
    definitions.read.return_value = [
        {
            "id": 11,
            "name": "Status",
            "property_type": "text",
            "options": None,
            "sequence": 10,
        },
        {
            "id": 12,
            "name": "Done",
            "property_type": "checkbox",
            "options": None,
            "sequence": 20,
        },
    ]

    values = _recordset(ids=[99])
    values.read.return_value = [
        {
            "id": 99,
            "property_id": 11,
            "value_text": "In progress",
            "value_number": None,
            "value_date": None,
            "value_bool": None,
            "value_user_id": None,
        }
    ]

    PropertyDefinition = MagicMock()
    PropertyDefinition.search.return_value = definitions
    PropertyValue = MagicMock()
    PropertyValue.search.return_value = values

    document.exists.return_value = document

    env = _env(
        {
            "document.document": MagicMock(browse=MagicMock(return_value=document)),
            "workspace.property.definition": PropertyDefinition,
            "workspace.property.value": PropertyValue,
        }
    )

    with _patch_env(env):
        response = WorkspacePropertiesView.as_view()(request, document_id=5)

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data["properties"]) == 2
    assert response.data["properties"][0]["definition"]["name"] == "Status"
    assert response.data["properties"][0]["value"] == "In progress"
    assert response.data["properties"][1]["value"] is None


def test_properties_patch_creates_value(api_factory: APIRequestFactory) -> None:
    request = api_factory.patch(
        "/api/workspace/documents/5/properties/",
        {"values": [{"property_id": 11, "value": "Done"}]},
        format="json",
    )
    _attach_session(request)

    document = _recordset(ids=[5])
    document.read.side_effect = [
        [{"workspace_id": 1}],
        [{"workspace_id": 1}],
    ]
    definitions = _recordset(ids=[11])
    definitions.read.return_value = [
        {"id": 11, "name": "Status", "property_type": "text", "options": None, "sequence": 10}
    ]
    values = _recordset(ids=[])
    stored_values = _recordset(
        ids=[99],
        rows=[
            {
                "id": 99,
                "property_id": 11,
                "value_text": "Done",
                "value_number": None,
                "value_date": None,
                "value_bool": None,
                "value_user_id": None,
            }
        ],
    )

    PropertyDefinition = MagicMock()
    PropertyDefinition.search.return_value = definitions
    definition_record = _recordset(ids=[11])
    definition_record.read.return_value = [{"property_type": "text"}]
    definition_record.exists.return_value = definition_record
    PropertyDefinition.browse.return_value = definition_record
    definitions.read.return_value = [
        {"id": 11, "name": "Status", "property_type": "text", "options": None, "sequence": 10}
    ]

    PropertyValue = MagicMock()
    PropertyValue.search.side_effect = [values, stored_values]
    stored_values.read.return_value = [
        {
            "id": 99,
            "property_id": 11,
            "value_text": "Done",
            "value_number": None,
            "value_date": None,
            "value_bool": None,
            "value_user_id": None,
        }
    ]

    document.exists.return_value = document

    env = _env(
        {
            "document.document": MagicMock(browse=MagicMock(return_value=document)),
            "workspace.property.definition": PropertyDefinition,
            "workspace.property.value": PropertyValue,
        }
    )

    with _patch_env(env):
        response = WorkspacePropertiesView.as_view()(request, document_id=5)

    assert response.status_code == status.HTTP_200_OK
    PropertyValue.create.assert_called_once()


def test_move_view_updates_parent_and_sequence(api_factory: APIRequestFactory) -> None:
    request = api_factory.post(
        "/api/workspace/documents/2/move/",
        {"parent_id": 1, "sequence": 30},
        format="json",
    )
    _attach_session(request)

    document = _recordset(ids=[2])
    document.read.side_effect = [
        [{"workspace_id": 1}],
        [{"id": 2, "name": "Moved", "icon": None, "parent_id": 1, "sequence": 30}],
    ]
    parent = _recordset(ids=[1])
    parent.read.return_value = [{"workspace_id": 1}]

    Document = MagicMock()
    Document.browse.side_effect = lambda doc_id: parent if doc_id == 1 else document
    document.exists.side_effect = lambda: document
    parent.exists.side_effect = lambda: parent

    env = _env({"document.document": Document})

    with _patch_env(env):
        response = WorkspaceMoveView.as_view()(request, document_id=2)

    assert response.status_code == status.HTTP_200_OK
    document.write.assert_called_once_with({"parent_id": 1, "sequence": 30})


def test_duplicate_view_creates_copy(api_factory: APIRequestFactory) -> None:
    request = api_factory.post(
        "/api/workspace/documents/2/duplicate/",
        {"include_children": False},
        format="json",
    )
    _attach_session(request)

    source = _recordset(ids=[2])
    source.read.side_effect = [
        [{"parent_id": 1}],
        [
            {
                "id": 2,
                "name": "Page",
                "content_type": "markdown",
                "content_html": None,
                "content_markdown": "Hello",
                "content_text": None,
                "icon": "📄",
                "workspace_id": 1,
                "sequence": 10,
            }
        ],
    ]
    duplicate = _recordset(ids=[3])
    duplicate.read.return_value = [
        {"id": 3, "name": "Page (Copy)", "icon": "📄", "parent_id": 1, "sequence": 10}
    ]

    Document = MagicMock()
    Document.browse.return_value = source
    Document.create.return_value = duplicate
    Document.search.return_value = _recordset(ids=[])

    PropertyValue = MagicMock()
    PropertyValue.search.return_value = _recordset(ids=[])

    source.exists.return_value = source

    env = _env(
        {
            "document.document": Document,
            "workspace.property.value": PropertyValue,
        }
    )

    with _patch_env(env):
        response = WorkspaceDuplicateView.as_view()(request, document_id=2)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["id"] == 3
    Document.create.assert_called_once()


def test_convert_view_markdown_to_html(api_factory: APIRequestFactory) -> None:
    request = api_factory.post("/api/workspace/documents/2/convert/", {}, format="json")
    _attach_session(request)

    document = _recordset(
        ids=[2],
        rows=[
            {
                "content_type": "markdown",
                "content_html": None,
                "content_markdown": "# Title",
                "content_text": None,
            },
            {
                "id": 2,
                "name": "Page",
                "content_type": "html",
                "content_html": "<h1>Title</h1>",
                "content_markdown": None,
            },
        ],
    )

    document.exists.return_value = document

    env = _env({"document.document": MagicMock(browse=MagicMock(return_value=document))})

    with _patch_env(env):
        response = WorkspaceConvertView.as_view()(request, document_id=2)

    assert response.status_code == status.HTTP_200_OK
    document.write.assert_called_once()
    assert document.write.call_args.args[0]["content_type"] == "html"


def test_create_page_view_uses_template_snapshot(api_factory: APIRequestFactory) -> None:
    request = api_factory.post(
        "/api/workspace/workspaces/1/pages/",
        {"name": "From template", "template_id": 4},
        format="json",
    )
    _attach_session(request)

    workspace = _recordset(ids=[1])
    template = _recordset(
        ids=[4],
        rows=[
            {
                "workspace_id": 1,
                "source_document_id": 9,
                "is_global": False,
                "content_type": "markdown",
                "content_html": None,
                "content_markdown": None,
                "content_text": None,
            }
        ],
    )
    source = _recordset(
        ids=[9],
        rows=[
            {
                "id": 9,
                "name": "Template source",
                "is_template": True,
                "content_type": "markdown",
                "content_html": None,
                "content_markdown": "Template body",
                "content_text": None,
                "icon": "📝",
                "workspace_id": 1,
                "sequence": 10,
            }
        ],
    )
    created = _recordset(
        ids=[10],
        rows=[{"id": 10, "name": "From template", "icon": "📝", "parent_id": None, "sequence": 10}],
    )

    Document = MagicMock()
    Document.browse.side_effect = lambda doc_id: source if doc_id == 9 else created
    Document.create.return_value = created
    source.exists.return_value = source
    created.exists.return_value = created

    Template = MagicMock()
    Template.browse.return_value = template
    template.exists.return_value = template

    PropertyValue = MagicMock()
    PropertyValue.search.return_value = _recordset(ids=[])

    workspace.exists.return_value = workspace

    env = _env(
        {
            "workspace.workspace": MagicMock(browse=MagicMock(return_value=workspace)),
            "workspace.template": Template,
            "document.document": Document,
            "workspace.property.value": PropertyValue,
        }
    )

    with _patch_env(env):
        response = WorkspaceCreatePageView.as_view()(request, workspace_id=1)

    assert response.status_code == status.HTTP_201_CREATED
    assert Document.create.call_args.args[0]["content_markdown"] == "Template body"


def test_create_page_view_requires_template_id(api_factory: APIRequestFactory) -> None:
    request = api_factory.post(
        "/api/workspace/workspaces/1/pages/",
        {"name": "Untitled"},
        format="json",
    )
    _attach_session(request)

    workspace = _recordset(ids=[1])
    workspace.exists.return_value = workspace

    env = _env({"workspace.workspace": MagicMock(browse=MagicMock(return_value=workspace))})

    with _patch_env(env), patch(
        "alycante.addons.workspace.controllers.workspace_api._",
        side_effect=lambda message: message,
    ):
        response = WorkspaceCreatePageView.as_view()(request, workspace_id=1)

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_create_page_view_uses_global_blank_template(api_factory: APIRequestFactory) -> None:
    request = api_factory.post(
        "/api/workspace/workspaces/1/pages/",
        {"name": "Blank page", "template_id": 2},
        format="json",
    )
    _attach_session(request)

    workspace = _recordset(ids=[1])
    template = _recordset(
        ids=[2],
        rows=[
            {
                "workspace_id": None,
                "source_document_id": 5,
                "is_global": True,
            }
        ],
    )
    source = _recordset(
        ids=[5],
        rows=[
            {
                "id": 5,
                "name": "Blank page",
                "is_template": True,
                "content_type": "markdown",
                "content_html": None,
                "content_markdown": "",
                "content_text": None,
                "icon": None,
                "workspace_id": None,
                "sequence": 10,
            }
        ],
    )
    created = _recordset(
        ids=[10],
        rows=[{"id": 10, "name": "Blank page", "icon": None, "parent_id": None, "sequence": 10}],
    )

    Document = MagicMock()
    Document.browse.side_effect = lambda doc_id: source if doc_id == 5 else created
    Document.create.return_value = created
    source.exists.return_value = source
    created.exists.return_value = created

    Template = MagicMock()
    Template.browse.return_value = template
    template.exists.return_value = template

    PropertyValue = MagicMock()
    PropertyValue.search.return_value = _recordset(ids=[])

    workspace.exists.return_value = workspace

    env = _env(
        {
            "workspace.workspace": MagicMock(browse=MagicMock(return_value=workspace)),
            "workspace.template": Template,
            "document.document": Document,
            "workspace.property.value": PropertyValue,
        }
    )

    with _patch_env(env):
        response = WorkspaceCreatePageView.as_view()(request, workspace_id=1)

    assert response.status_code == status.HTTP_201_CREATED
    assert Document.create.call_args.args[0]["content_type"] == "markdown"
    assert Document.create.call_args.args[0]["content_markdown"] == ""


def test_favorite_view_toggles_state(api_factory: APIRequestFactory) -> None:
    request = api_factory.post("/api/workspace/documents/2/favorite/", {}, format="json")
    _attach_session(request, user_id=3)

    document = _recordset(ids=[2])
    favorite = _recordset(ids=[8])

    Favorite = MagicMock()
    Favorite.search.return_value = favorite

    document.exists.return_value = document

    env = _env(
        {
            "document.document": MagicMock(browse=MagicMock(return_value=document)),
            "workspace.favorite": Favorite,
        },
        user_id=3,
    )

    with _patch_env(env):
        response = WorkspaceFavoriteView.as_view()(request, document_id=2)

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"is_favorite": False}
    favorite.unlink.assert_called_once()


def test_view_endpoint_records_recent_page(api_factory: APIRequestFactory) -> None:
    request = api_factory.post("/api/workspace/documents/2/view/", {}, format="json")
    _attach_session(request, user_id=4)

    document = _recordset(ids=[2])
    PageView = MagicMock()
    PageView.search.return_value = _recordset(ids=[])

    document.exists.return_value = document

    env = _env(
        {
            "document.document": MagicMock(browse=MagicMock(return_value=document)),
            "workspace.page.view": PageView,
        },
        user_id=4,
    )

    with _patch_env(env):
        response = WorkspacePageViewView.as_view()(request, document_id=2)

    assert response.status_code == status.HTTP_200_OK
    PageView.create.assert_called_once()


def test_embedded_records_view_returns_target_model_rows(api_factory: APIRequestFactory) -> None:
    request = api_factory.get("/api/workspace/embedded-databases/6/records/")
    _attach_session(request)

    embed = _recordset(
        ids=[6],
        rows=[
            {
                "model_name": "project.task",
                "view_type": "table",
                "fields_config": '["name", "status"]',
                "domain": '[["status", "=", "todo"]]',
                "sequence": 10,
            }
        ],
    )
    records = _recordset(ids=[1, 2])
    records.read.return_value = [
        {"id": 1, "name": "Task A", "status": "todo"},
        {"id": 2, "name": "Task B", "status": "todo"},
    ]

    Task = MagicMock()
    Task.search.return_value = records

    embed.exists.return_value = embed

    env = _env(
        {
            "workspace.embedded.database": MagicMock(browse=MagicMock(return_value=embed)),
            "project.task": Task,
        },
        registry={"project.task": Task},
    )

    with _patch_env(env):
        response = WorkspaceEmbeddedRecordsView.as_view()(request, embedded_database_id=6)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["records"][0]["name"] == "Task A"


def test_workspace_routes_register_on_addon_load() -> None:
    route_registry.clear()
    _import_controller_modules("workspace")

    route = route_registry.get("workspace.api.tree")
    assert route.path == "workspace/workspaces/<int:workspace_id>/tree/"
    assert route.methods == ("GET",)

    properties_route = route_registry.get("workspace.api.properties")
    assert properties_route.methods == ("GET", "PATCH")

    route_registry.unregister_module("workspace")
