"""Workspace PDF import and the workspace-scoped viewer endpoint."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.addons.workspace_pdf.controllers import workspace_pdf_api
from alycante.addons.workspace_pdf.controllers.workspace_pdf_api import (
    WorkspacePdfImportView,
    WorkspacePdfViewerView,
)
from alycante.filestore import checksum, get_filestore
from alycante.http.auth import login_user
from alycante.http.pages import load_view_registries, page_extension_registry, page_registry
from alycante.http.registry import route_registry
from alycante.modules.registry import _import_controller_modules, _read_manifest

PDF_BYTES = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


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


def _env(models: dict[str, MagicMock]) -> MagicMock:
    users = MagicMock()
    users.browse.return_value = _mock_active_user()
    all_models = {"core.users": users, **models}
    env = MagicMock()
    env.__getitem__.side_effect = lambda name: all_models[name]
    env.sudo.return_value = env
    return env


@contextmanager
def _patch_env(env: MagicMock) -> Iterator[None]:
    with (
        patch(
            "alycante.addons.workspace_pdf.controllers.workspace_pdf_api.get_env",
            return_value=env,
        ),
        patch("alycante.http.views.get_env", return_value=env),
    ):
        yield


def _workspace(workspace_id: int = 3) -> MagicMock:
    workspace = _recordset(ids=[workspace_id])
    workspace.exists.return_value = workspace
    model = MagicMock()
    model.browse.return_value = workspace
    return model


@pytest.fixture
def api_factory() -> APIRequestFactory:
    return APIRequestFactory()


def _store_pdf(tmp_path, monkeypatch: pytest.MonkeyPatch, payload: bytes = PDF_BYTES) -> str:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    store = get_filestore()
    return store.relative_path(store.put(payload))


def test_manifest_depends_on_document_pdf_and_workspace() -> None:
    manifest = _read_manifest("workspace_pdf")
    assert manifest["depends"] == ["document_pdf", "workspace"]
    assert "views/WorkspacePdfViewer.tsx" in manifest["pages"]
    assert "views/WorkspaceBrowserExtension.tsx" in manifest["pages"]


def test_workspace_pdf_routes_register_on_addon_load() -> None:
    route_registry.clear()
    _import_controller_modules("workspace_pdf")

    imported = route_registry.get("workspace_pdf.import")
    assert imported.path == "workspace_pdf/workspaces/<int:workspace_id>/import/"
    assert imported.methods == ("POST",)

    viewer = route_registry.get("workspace_pdf.viewer")
    assert viewer.path == (
        "workspace_pdf/workspaces/<int:workspace_id>/documents/<int:document_id>/file/"
    )
    assert viewer.methods == ("GET",)


def test_workspace_pdf_pages_register() -> None:
    load_view_registries(["document", "document_pdf", "workspace", "workspace_pdf"])

    viewer = page_registry.get("workspace_pdf.viewer")
    assert viewer.path == "/workspace/workspaces/:id/pdf/:documentId"
    assert viewer.addon == "workspace_pdf"

    extension = page_extension_registry.get("workspace_pdf.browser")
    assert extension.inherit == "workspace.browser"
    assert extension.addon == "workspace_pdf"
    browser = page_registry.get("workspace.browser")
    assert any(item.addon == "workspace_pdf" for item in browser.extensions)


def test_import_sets_workspace_id_and_stores_the_pdf(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    upload = SimpleUploadedFile("spec.pdf", PDF_BYTES, content_type="application/pdf")
    request = api_factory.post(
        "/api/workspace_pdf/workspaces/3/import/",
        {"file": upload, "parent_id": "8"},
        format="multipart",
    )
    _attach_session(request)

    parent = _recordset(ids=[8], rows=[{"workspace_id": 3}])
    parent.exists.return_value = parent
    created = _recordset(
        ids=[12],
        rows=[
            {
                "id": 12,
                "name": "spec.pdf",
                "content_type": "pdf",
                "workspace_id": 3,
                "parent_id": 8,
            }
        ],
    )
    documents = MagicMock()
    documents.browse.return_value = parent
    documents.create.return_value = created
    env = _env(
        {
            "workspace.workspace": _workspace(3),
            "document.document": documents,
        }
    )

    with _patch_env(env):
        response = WorkspacePdfImportView.as_view()(request, workspace_id=3)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["id"] == 12
    assert response.data["workspace_id"] == 3
    values = documents.create.call_args.args[0]
    assert values["name"] == "spec.pdf"
    assert values["content_type"] == "pdf"
    assert values["workspace_id"] == 3
    assert values["parent_id"] == 8
    assert values["is_template"] is False
    digest = checksum(PDF_BYTES)
    assert values["content_location"] == f"{digest[:2]}/{digest}"
    assert get_filestore().get(digest) == PDF_BYTES


@pytest.mark.parametrize(
    ("filename", "payload"),
    [
        ("notes.txt", PDF_BYTES),
        ("notes.pdf", b"hello"),
    ],
)
def test_import_rejects_non_pdf(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    api_factory: APIRequestFactory,
    filename: str,
    payload: bytes,
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    upload = SimpleUploadedFile(filename, payload, content_type="application/octet-stream")
    request = api_factory.post(
        "/api/workspace_pdf/workspaces/3/import/",
        {"file": upload},
        format="multipart",
    )
    _attach_session(request)
    documents = MagicMock()
    env = _env(
        {
            "workspace.workspace": _workspace(3),
            "document.document": documents,
        }
    )

    with _patch_env(env):
        response = WorkspacePdfImportView.as_view()(request, workspace_id=3)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "PDF" in response.data["error"]
    documents.create.assert_not_called()
    assert list(tmp_path.rglob("*")) == []


def test_import_rejects_parent_from_another_workspace(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    upload = SimpleUploadedFile("spec.pdf", PDF_BYTES, content_type="application/pdf")
    request = api_factory.post(
        "/api/workspace_pdf/workspaces/3/import/",
        {"file": upload, "parent_id": "8"},
        format="multipart",
    )
    _attach_session(request)

    parent = _recordset(ids=[8], rows=[{"workspace_id": 4}])
    parent.exists.return_value = parent
    documents = MagicMock()
    documents.browse.return_value = parent
    env = _env(
        {
            "workspace.workspace": _workspace(3),
            "document.document": documents,
        }
    )

    with _patch_env(env):
        response = WorkspacePdfImportView.as_view()(request, workspace_id=3)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "belong" in response.data["error"]
    documents.create.assert_not_called()


def test_import_rejects_oversized_pdf(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    monkeypatch.setattr(workspace_pdf_api, "MAX_PDF_BYTES", 8)
    upload = SimpleUploadedFile("spec.pdf", PDF_BYTES, content_type="application/pdf")
    request = api_factory.post(
        "/api/workspace_pdf/workspaces/3/import/",
        {"file": upload},
        format="multipart",
    )
    _attach_session(request)
    documents = MagicMock()
    env = _env(
        {
            "workspace.workspace": _workspace(3),
            "document.document": documents,
        }
    )

    with _patch_env(env):
        response = WorkspacePdfImportView.as_view()(request, workspace_id=3)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "25 MB" in response.data["error"]
    documents.create.assert_not_called()


def test_viewer_serves_pdf_that_belongs_to_the_workspace(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    location = _store_pdf(tmp_path, monkeypatch)
    request = api_factory.get("/api/workspace_pdf/workspaces/3/documents/12/file/")
    _attach_session(request)

    document = _recordset(
        ids=[12],
        rows=[
            {
                "name": "spec.pdf",
                "content_type": "pdf",
                "workspace_id": 3,
                "content_location": location,
            }
        ],
    )
    document.exists.return_value = document
    documents = MagicMock()
    documents.browse.return_value = document
    env = _env(
        {
            "workspace.workspace": _workspace(3),
            "document.document": documents,
        }
    )

    with _patch_env(env):
        response = WorkspacePdfViewerView.as_view()(request, workspace_id=3, document_id=12)

    assert response.status_code == status.HTTP_200_OK
    assert response["Content-Type"].startswith("application/pdf")
    assert response["Content-Disposition"].startswith("inline;")
    assert response["Cross-Origin-Opener-Policy"] == "unsafe-none"
    assert response.content == PDF_BYTES


def test_viewer_refuses_document_from_another_workspace(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    location = _store_pdf(tmp_path, monkeypatch)
    request = api_factory.get("/api/workspace_pdf/workspaces/3/documents/12/file/")
    _attach_session(request)

    document = _recordset(
        ids=[12],
        rows=[
            {
                "name": "other.pdf",
                "content_type": "pdf",
                "workspace_id": 9,
                "content_location": location,
            }
        ],
    )
    document.exists.return_value = document
    documents = MagicMock()
    documents.browse.return_value = document
    env = _env(
        {
            "workspace.workspace": _workspace(3),
            "document.document": documents,
        }
    )

    with _patch_env(env):
        response = WorkspacePdfViewerView.as_view()(request, workspace_id=3, document_id=12)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "belong" in response.data["error"]


def test_viewer_refuses_non_pdf_document(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    location = _store_pdf(tmp_path, monkeypatch)
    request = api_factory.get("/api/workspace_pdf/workspaces/3/documents/12/file/")
    _attach_session(request)

    document = _recordset(
        ids=[12],
        rows=[
            {
                "name": "Notes",
                "content_type": "markdown",
                "workspace_id": 3,
                "content_location": location,
            }
        ],
    )
    document.exists.return_value = document
    documents = MagicMock()
    documents.browse.return_value = document
    env = _env(
        {
            "workspace.workspace": _workspace(3),
            "document.document": documents,
        }
    )

    with _patch_env(env):
        response = WorkspacePdfViewerView.as_view()(request, workspace_id=3, document_id=12)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "PDF" in response.data["error"]
