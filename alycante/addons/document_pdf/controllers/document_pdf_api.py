"""Import a PDF as a document and stream the stored file."""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Any

from django.http import HttpResponse
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from alycante.exceptions import AccessError, AlycanteError, MissingError, ValidationError
from alycante.filestore import checksum, get_filestore
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import AuthenticatedAPIView, orm_error_response
from alycante.i18n import _
from alycante.orm.filestore import stored_filestore_location

MAX_PDF_BYTES = 25 * 1024 * 1024
PDF_MAGIC = b"%PDF-"
_PDF_FIELDS = ("name", "content_type", "content_location")
_IMPORT_FIELDS = ("id", "name", "content_type")


def _handle(handler):
    try:
        return handler()
    except (ValidationError, MissingError, AccessError, AlycanteError) as exc:
        return orm_error_response(exc)


def _pdf_filename(raw_name: str) -> str:
    filename = PurePosixPath(raw_name.replace("\\", "/")).name.strip()
    if not filename or not filename.lower().endswith(".pdf"):
        raise ValidationError(_("Only PDF files can be imported."))
    return filename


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


def _get_document(env: Any, document_id: int) -> Any:
    document = env["document.document"].browse(int(document_id)).exists()
    if not document:
        raise MissingError(
            _("Document %(document_id)r not found.") % {"document_id": document_id}
        )
    return document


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
    "document_pdf/import/",
    name="document_pdf.import",
    module="document_pdf",
    methods=("POST",),
)
class DocumentPdfImportView(AuthenticatedAPIView):
    def post(self, request: Request) -> Response:
        def handler() -> Response:
            filename, payload = _uploaded_pdf(request)
            env = get_env()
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
                },
                status=status.HTTP_201_CREATED,
            )

        return _handle(handler)


@route(
    "document_pdf/documents/<int:document_id>/file/",
    name="document_pdf.file",
    module="document_pdf",
    methods=("GET",),
)
class DocumentPdfFileView(AuthenticatedAPIView):
    """Stream a PDF document. Other content types are not found."""

    def get(self, request: Request, document_id: int) -> HttpResponse | Response:
        def handler() -> HttpResponse:
            env = get_env()
            document = _get_document(env, document_id)
            row = document.read(list(_PDF_FIELDS))[0]
            if row.get("content_type") != "pdf":
                raise MissingError(_("This document is not a PDF."))
            payload = _pdf_file_bytes(row)
            filename = row.get("name") if isinstance(row.get("name"), str) else "document.pdf"
            return _pdf_http_response(payload, filename or "document.pdf")

        return _handle(handler)
