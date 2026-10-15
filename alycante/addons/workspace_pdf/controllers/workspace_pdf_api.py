"""Import a PDF into a workspace and stream it back for that workspace only."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any

from django.http import HttpResponse
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from alycante.addons.workspace.access import assert_can_manage_workspace
from alycante.exceptions import AccessError, AlycanteError, MissingError, ValidationError
from alycante.filestore import checksum, get_filestore
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import AuthenticatedAPIView, orm_error_response
from alycante.i18n import _
from alycante.orm.filestore import stored_filestore_location

MAX_PDF_BYTES = 25 * 1024 * 1024
PDF_MAGIC = b"%PDF-"
_PDF_FIELDS = ("name", "content_type", "workspace_id", "content_location")
_IMPORT_FIELDS = ("id", "name", "content_type", "workspace_id", "parent_id")


def _handle(handler):
    try:
        return handler()
    except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
        return orm_error_response(exc)


def _coerce_id(value: Any) -> int | None:
    if isinstance(value, dict):
        value = value.get("id")
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    if parsed <= 0:
        return None
    return parsed


def _pdf_filename(raw_name: str) -> str:
    filename = PurePosixPath(raw_name.replace("\\", "/")).name.strip()
    if not filename or not filename.lower().endswith(".pdf"):
        raise ValidationError(_("Only PDF files can be imported."))
    return filename


def _optional_parent_id(raw: Any) -> int | None:
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else None
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool):
        raise ValidationError(_("parent_id must be an integer."))
    try:
        parent_id = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError(_("parent_id must be an integer.")) from exc
    if parent_id <= 0:
        raise ValidationError(_("parent_id must be an integer."))
    return parent_id


def _request_parent_id(request: Request) -> int | None:
    data = getattr(request, "data", None)
    raw = None
    if data is not None and hasattr(data, "get"):
        try:
            contains = "parent_id" in data
        except TypeError:
            contains = False
        raw = data.get("parent_id") if contains else request.query_params.get("parent_id")
    else:
        raw = request.query_params.get("parent_id")
    return _optional_parent_id(raw)


def _uploaded_pdf(request: Request) -> tuple[str, bytes]:
    upload = request.FILES.get("file")
    if upload is None:
        data = getattr(request, "data", None)
        candidate = data.get("file") if data is not None and hasattr(data, "get") else None
        if candidate is not None and hasattr(candidate, "read"):
            upload = candidate
    if upload is None:
        raise ValidationError(_("A PDF file is required."))

    filename = _pdf_filename(str(getattr(upload, "name", "") or ""))
    size = getattr(upload, "size", None)
    if isinstance(size, int) and size > MAX_PDF_BYTES:
        raise ValidationError(_("PDF files must be 25 MB or smaller."))

    payload = upload.read()
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    if not isinstance(payload, (bytes, bytearray)):
        raise ValidationError(_("Only PDF files can be imported."))
    payload = bytes(payload)
    if len(payload) > MAX_PDF_BYTES:
        raise ValidationError(_("PDF files must be 25 MB or smaller."))
    if not payload.startswith(PDF_MAGIC):
        raise ValidationError(_("Only PDF files can be imported."))
    return filename, payload


def _get_workspace(env: Any, workspace_id: int) -> Any:
    workspace = env["workspace.workspace"].browse(int(workspace_id)).exists()
    if not workspace:
        raise MissingError(
            _("Workspace %(workspace_id)r not found.") % {"workspace_id": workspace_id}
        )
    return workspace


def _get_document(env: Any, document_id: int) -> Any:
    document = env["document.document"].browse(int(document_id)).exists()
    if not document:
        raise MissingError(
            _("Document %(document_id)r not found.") % {"document_id": document_id}
        )
    return document


def _pdf_row_in_workspace(env: Any, workspace_id: int, document_id: int) -> dict[str, Any]:
    _get_workspace(env, workspace_id)
    document = _get_document(env, document_id)
    row = document.read(list(_PDF_FIELDS))[0]
    doc_workspace_id = _coerce_id(row.get("workspace_id"))
    if doc_workspace_id is None or doc_workspace_id != int(workspace_id):
        raise MissingError(_("Document does not belong to this workspace."))
    if row.get("content_type") != "pdf":
        raise MissingError(_("This document is not a PDF."))
    return row


def _pdf_file_bytes(row: dict[str, Any]) -> bytes:
    location = stored_filestore_location(row.get("content_location"))
    if location is None:
        raise MissingError(_("PDF file not found."))
    return get_filestore().resolve(location).read_bytes()


def _inline_content_disposition(filename: str) -> str:
    cleaned = "".join(ch for ch in filename if ch not in {'"', "\\", "\r", "\n"}).strip()
    if not cleaned:
        cleaned = "document.pdf"
    return f'inline; filename="{cleaned}"'


def _pdf_http_response(payload: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(payload, content_type="application/pdf")
    response["Content-Disposition"] = _inline_content_disposition(filename or "document.pdf")
    # Chromium's built-in viewer never finishes when the PDF response
    # inherits Cross-Origin-Opener-Policy: same-origin.
    response["Cross-Origin-Opener-Policy"] = "unsafe-none"
    return response


@route(
    "workspace_pdf/workspaces/<int:workspace_id>/import/",
    name="workspace_pdf.import",
    module="workspace_pdf",
    methods=("POST",),
)
class WorkspacePdfImportView(AuthenticatedAPIView):
    def post(self, request: Request, workspace_id: int) -> Response:
        def handler() -> Response:
            filename, payload = _uploaded_pdf(request)
            parent_id = _request_parent_id(request)
            env = get_env()
            _get_workspace(env, workspace_id)
            assert_can_manage_workspace(env, workspace_id)
            if parent_id is not None:
                parent = _get_document(env, parent_id)
                parent_row = parent.read(["workspace_id"])[0]
                parent_workspace_id = _coerce_id(parent_row.get("workspace_id"))
                if parent_workspace_id is None or parent_workspace_id != int(workspace_id):
                    raise MissingError(_("Document does not belong to this workspace."))

            store = get_filestore()
            digest = checksum(payload)
            existed = store.exists(digest)
            store.put(payload)
            location = store.relative_path(digest)
            try:
                document = env["document.document"].create(
                    {
                        "name": filename,
                        "content_type": "pdf",
                        "content_location": location,
                        "workspace_id": int(workspace_id),
                        "parent_id": parent_id,
                        "is_template": False,
                    }
                )
            except Exception:
                if not existed:
                    store.delete(digest)
                raise

            row = document.read(list(_IMPORT_FIELDS))[0]
            return Response(
                {
                    "id": row.get("id", document.id),
                    "name": row.get("name") or filename,
                    "content_type": "pdf",
                    "workspace_id": int(workspace_id),
                    "parent_id": row.get("parent_id", parent_id),
                },
                status=status.HTTP_201_CREATED,
            )

        return _handle(handler)


@route(
    "workspace_pdf/workspaces/<int:workspace_id>/documents/<int:document_id>/file/",
    name="workspace_pdf.viewer",
    module="workspace_pdf",
    methods=("GET",),
)
class WorkspacePdfViewerView(AuthenticatedAPIView):
    """Stream a workspace PDF. Documents from another workspace are not found."""

    def get(self, request: Request, workspace_id: int, document_id: int) -> HttpResponse | Response:
        def handler() -> HttpResponse:
            env = get_env()
            row = _pdf_row_in_workspace(env, workspace_id, document_id)
            payload = _pdf_file_bytes(row)
            filename = row.get("name") if isinstance(row.get("name"), str) else "document.pdf"
            return _pdf_http_response(payload, filename or "document.pdf")

        return _handle(handler)
