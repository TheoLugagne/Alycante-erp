"""Document PDF import and the file streaming endpoint."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.addons.document_pdf.controllers import document_pdf_api
from alycante.addons.document_pdf.controllers.document_pdf_api import (
    DocumentPdfFileView,
    DocumentPdfImportView,
)
from alycante.exceptions import ValidationError
from alycante.filestore import checksum, get_filestore
from alycante.http.auth import login_user
from alycante.http.registry import route_registry
from alycante.modules.registry import _import_controller_modules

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


def _env(documents: MagicMock) -> MagicMock:
    users = MagicMock()
    users.browse.return_value = _mock_active_user()
    env = MagicMock()
    env.__getitem__.side_effect = lambda name: users if name == "core.users" else documents
    env.sudo.return_value = env
    return env


@contextmanager
def _patch_env(env: MagicMock) -> Iterator[None]:
    with (
        patch(
            "alycante.addons.document_pdf.controllers.document_pdf_api.get_env",
            return_value=env,
        ),
        patch("alycante.http.views.get_env", return_value=env),
    ):
        yield


@pytest.fixture
def api_factory() -> APIRequestFactory:
    return APIRequestFactory()


def _store_pdf(tmp_path, monkeypatch: pytest.MonkeyPatch, payload: bytes = PDF_BYTES) -> str:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    store = get_filestore()
    return store.relative_path(store.put(payload))


def test_document_pdf_routes_register_on_addon_load() -> None:
    route_registry.clear()
    _import_controller_modules("document_pdf")

    imported = route_registry.get("document_pdf.import")
    assert imported.path == "document_pdf/import/"
    assert imported.methods == ("POST",)

    streamed = route_registry.get("document_pdf.file")
    assert streamed.path == "document_pdf/documents/<int:document_id>/file/"
    assert streamed.methods == ("GET",)


def test_import_creates_pdf_document_and_file_endpoint_serves_it(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    upload = SimpleUploadedFile(
        "reports/spec.PDF",
        PDF_BYTES,
        content_type="application/octet-stream",
    )
    request = api_factory.post(
        "/api/document_pdf/import/",
        {"file": upload},
        format="multipart",
    )
    _attach_session(request)

    digest = checksum(PDF_BYTES)
    location = f"{digest[:2]}/{digest}"
    created = _recordset(
        ids=[7],
        rows=[{"id": 7, "name": "spec.PDF", "content_type": "pdf"}],
    )
    documents = MagicMock()
    documents.create.return_value = created
    env = _env(documents)

    with _patch_env(env):
        response = DocumentPdfImportView.as_view()(request)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data == {"id": 7, "name": "spec.PDF", "content_type": "pdf"}
    documents.create.assert_called_once_with(
        {
            "name": "spec.PDF",
            "content_type": "pdf",
            "content_location": location,
        }
    )
    assert get_filestore().get(digest) == PDF_BYTES

    file_request = api_factory.get("/api/document_pdf/documents/7/file/")
    _attach_session(file_request)
    stored = _recordset(
        ids=[7],
        rows=[
            {
                "name": "spec.PDF",
                "content_type": "pdf",
                "content_location": location,
            }
        ],
    )
    stored.exists.return_value = stored
    documents.browse.return_value = stored

    with _patch_env(env):
        streamed = DocumentPdfFileView.as_view()(file_request, document_id=7)

    assert streamed.status_code == status.HTTP_200_OK
    assert streamed["Content-Type"].startswith("application/pdf")
    assert streamed["Content-Disposition"] == 'inline; filename="spec.PDF"'
    assert streamed["Cross-Origin-Opener-Policy"] == "unsafe-none"
    assert streamed.content == PDF_BYTES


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
        "/api/document_pdf/import/",
        {"file": upload},
        format="multipart",
    )
    _attach_session(request)
    documents = MagicMock()
    env = _env(documents)

    with _patch_env(env):
        response = DocumentPdfImportView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "PDF" in response.data["error"]
    documents.create.assert_not_called()
    assert list(tmp_path.rglob("*")) == []


def test_import_requires_a_file(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    request = api_factory.post("/api/document_pdf/import/", {}, format="multipart")
    _attach_session(request)
    documents = MagicMock()

    with _patch_env(_env(documents)):
        response = DocumentPdfImportView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "PDF" in response.data["error"]
    documents.create.assert_not_called()


def test_import_rejects_oversized_pdf(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    monkeypatch.setattr(document_pdf_api, "MAX_PDF_BYTES", 8)
    upload = SimpleUploadedFile("spec.pdf", PDF_BYTES, content_type="application/pdf")
    request = api_factory.post(
        "/api/document_pdf/import/",
        {"file": upload},
        format="multipart",
    )
    _attach_session(request)
    documents = MagicMock()

    with _patch_env(_env(documents)):
        response = DocumentPdfImportView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "25 MB" in response.data["error"]
    documents.create.assert_not_called()
    assert list(tmp_path.rglob("*")) == []


def test_import_removes_new_file_when_create_fails(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    upload = SimpleUploadedFile("spec.pdf", PDF_BYTES, content_type="application/pdf")
    request = api_factory.post(
        "/api/document_pdf/import/",
        {"file": upload},
        format="multipart",
    )
    _attach_session(request)
    documents = MagicMock()
    documents.create.side_effect = ValidationError("PDF documents require a stored file.")

    with _patch_env(_env(documents)):
        response = DocumentPdfImportView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert not get_filestore().exists(checksum(PDF_BYTES))


def test_import_keeps_shared_file_when_create_fails(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    location = _store_pdf(tmp_path, monkeypatch)
    upload = SimpleUploadedFile("spec.pdf", PDF_BYTES, content_type="application/pdf")
    request = api_factory.post(
        "/api/document_pdf/import/",
        {"file": upload},
        format="multipart",
    )
    _attach_session(request)
    documents = MagicMock()
    documents.create.side_effect = ValidationError("PDF documents require a stored file.")

    with _patch_env(_env(documents)):
        response = DocumentPdfImportView.as_view()(request)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert get_filestore().resolve(location).read_bytes() == PDF_BYTES


def test_import_and_file_require_authentication(
    api_factory: APIRequestFactory,
) -> None:
    upload = SimpleUploadedFile("spec.pdf", PDF_BYTES, content_type="application/pdf")
    import_request = api_factory.post(
        "/api/document_pdf/import/",
        {"file": upload},
        format="multipart",
    )
    import_request.session = SessionStore()
    import_response = DocumentPdfImportView.as_view()(import_request)
    assert import_response.status_code == status.HTTP_401_UNAUTHORIZED

    file_request = api_factory.get("/api/document_pdf/documents/7/file/")
    file_request.session = SessionStore()
    file_response = DocumentPdfFileView.as_view()(file_request, document_id=7)
    assert file_response.status_code == status.HTTP_401_UNAUTHORIZED


def test_file_endpoint_refuses_non_pdf_document(
    tmp_path, monkeypatch: pytest.MonkeyPatch, api_factory: APIRequestFactory
) -> None:
    location = _store_pdf(tmp_path, monkeypatch, b"# Notes")
    request = api_factory.get("/api/document_pdf/documents/4/file/")
    _attach_session(request)

    document = _recordset(
        ids=[4],
        rows=[
            {
                "name": "Notes",
                "content_type": "markdown",
                "content_location": location,
            }
        ],
    )
    document.exists.return_value = document
    documents = MagicMock()
    documents.browse.return_value = document

    with _patch_env(_env(documents)):
        response = DocumentPdfFileView.as_view()(request, document_id=4)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "PDF" in response.data["error"]


def test_file_endpoint_refuses_missing_document(
    api_factory: APIRequestFactory,
) -> None:
    request = api_factory.get("/api/document_pdf/documents/4/file/")
    _attach_session(request)
    missing = _recordset(ids=[])
    missing.exists.return_value = missing
    documents = MagicMock()
    documents.browse.return_value = missing

    with _patch_env(_env(documents)):
        response = DocumentPdfFileView.as_view()(request, document_id=4)

    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_file_endpoint_refuses_pdf_without_stored_file(
    api_factory: APIRequestFactory,
) -> None:
    request = api_factory.get("/api/document_pdf/documents/4/file/")
    _attach_session(request)
    document = _recordset(
        ids=[4],
        rows=[
            {
                "name": "missing.pdf",
                "content_type": "pdf",
                "content_location": None,
            }
        ],
    )
    document.exists.return_value = document
    documents = MagicMock()
    documents.browse.return_value = document

    with _patch_env(_env(documents)):
        response = DocumentPdfFileView.as_view()(request, document_id=4)

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "not found" in response.data["error"]
