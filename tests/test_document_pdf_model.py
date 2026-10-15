"""PDF documents reuse content_location and add no document columns."""

from __future__ import annotations

from pathlib import Path

import pytest

from alycante.addons.document_pdf.models.DocumentExtension import DocumentPdfExtension
from alycante.exceptions import ValidationError
from alycante.filestore import checksum, get_filestore
from alycante.modules.registry import _purge_addon_modules, discover_addons, load_addon
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset
from alycante.orm.tables import TableManager
from tests.test_orm_filestore import _make_env

PDF_BYTES = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


def _pdf_location(payload: bytes = PDF_BYTES) -> str:
    store = get_filestore()
    return store.relative_path(store.put(payload))


def _make_document_model(reg: ModelRegistry) -> type[Model]:
    class Document(Model):
        _name = "document.document"
        _registry = reg
        _table = "document_document"
        _description = "Document"

        name = fields.Char(required=True)
        content_type = fields.Selection(
            [("html", "HTML"), ("markdown", "Markdown"), ("text", "Text")],
            required=True,
        )
        content_html = fields.Html(filestore="content_location")
        content_markdown = fields.Markdown(filestore="content_location")
        content_text = fields.Text(filestore="content_location")
        content_location = fields.Char(readonly=True, index=True)

    reg.register_extension(DocumentPdfExtension)
    reg.resolve_inheritance()
    return Document


def test_document_pdf_addon_adds_no_document_columns() -> None:
    for slug in ("document_pdf", "document", "core"):
        _purge_addon_modules(slug)

    registry = ModelRegistry()
    loaded: set[str] = set()
    for slug in discover_addons(["document_pdf"]):
        load_addon(slug, registry=registry, load_http=False, _loaded=loaded)

    document = registry["document.document"]
    selection = document._fields["content_type"].selection
    assert [key for key, _label in selection] == ["html", "markdown", "text", "pdf"]
    for name in ("content_pdf", "pdf_filename", "pdf_location"):
        assert name not in document._fields
    assert document._fields["content_location"].store is True

    columns = " ".join(TableManager()._column_definitions(document))
    assert '"content_location"' in columns
    assert '"name"' in columns
    for name in ("content_pdf", "pdf_filename", "pdf_location", "content_html"):
        assert f'"{name}"' not in columns


def test_pdf_create_stores_existing_filestore_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)
    location = _pdf_location()

    created = Recordset(env, Document).create(
        {
            "name": "spec.pdf",
            "content_type": "pdf",
            "content_location": location,
        }
    )
    row = tables["document_document"][created.id]
    digest = checksum(PDF_BYTES)
    assert row["name"] == "spec.pdf"
    assert row["content_type"] == "pdf"
    assert row["content_location"] == f"{digest[:2]}/{digest}"
    assert get_filestore().get(digest) == PDF_BYTES
    assert "content_pdf" not in row

    env.cache = {}
    read_row = Recordset(env, Document, [created.id]).read(
        [
            "name",
            "content_type",
            "content_location",
            "content_html",
            "content_markdown",
            "content_text",
        ]
    )[0]
    assert read_row["content_type"] == "pdf"
    assert read_row["content_location"] == location
    assert read_row["content_html"] is None
    assert read_row["content_markdown"] is None
    assert read_row["content_text"] is None


def test_pdf_create_without_location_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)

    with pytest.raises(ValidationError, match="stored file"):
        Recordset(env, Document).create(
            {"name": "empty.pdf", "content_type": "pdf"}
        )
    assert tables.get("document_document", {}) == {}


def test_pdf_create_rejects_location_that_is_not_stored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)
    missing = "ab/" + ("c" * 64)

    with pytest.raises(ValidationError, match="stored file"):
        Recordset(env, Document).create(
            {
                "name": "missing.pdf",
                "content_type": "pdf",
                "content_location": missing,
            }
        )
    assert tables.get("document_document", {}) == {}


@pytest.mark.parametrize(
    ("content_type", "field_name", "body"),
    [
        ("html", "content_html", "<p>Café</p>"),
        ("markdown", "content_markdown", "# Café"),
        ("text", "content_text", "Café"),
    ],
)
def test_text_documents_still_round_trip_as_utf8(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    content_type: str,
    field_name: str,
    body: str,
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)
    payload = body.encode("utf-8")
    digest = checksum(payload)

    created = Recordset(env, Document).create(
        {
            "name": "Note",
            "content_type": content_type,
            field_name: body,
            "content_location": "ff/" + ("d" * 64),
        }
    )
    assert tables["document_document"][created.id]["content_location"] == (
        f"{digest[:2]}/{digest}"
    )
    assert get_filestore().get(digest) == payload

    env.cache = {}
    row = Recordset(env, Document, [created.id]).read(
        ["content_type", "content_html", "content_markdown", "content_text"]
    )[0]
    assert row["content_type"] == content_type
    assert row[field_name] == body
    for other in ("content_html", "content_markdown", "content_text"):
        if other != field_name:
            assert row[other] is None


def test_write_cannot_set_content_location(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)
    location = _pdf_location()
    created = Recordset(env, Document).create(
        {
            "name": "spec.pdf",
            "content_type": "pdf",
            "content_location": location,
        }
    )
    other = _pdf_location(b"%PDF-1.4\nother\n")

    Recordset(env, Document, [created.id]).write(
        {"name": "renamed.pdf", "content_location": other}
    )
    assert tables["document_document"][created.id]["name"] == "renamed.pdf"
    assert tables["document_document"][created.id]["content_location"] == location


def test_write_rejects_pdf_without_stored_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)
    created = Recordset(env, Document).create(
        {"name": "Empty", "content_type": "markdown", "content_markdown": ""}
    )

    with pytest.raises(ValidationError, match="stored file"):
        Recordset(env, Document, [created.id]).write({"content_type": "pdf"})
    assert tables["document_document"][created.id]["content_type"] == "markdown"


def test_unlink_removes_unreferenced_pdf_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, _tables = _make_env(reg)
    location = _pdf_location()
    digest = checksum(PDF_BYTES)
    first = Recordset(env, Document).create(
        {"name": "a.pdf", "content_type": "pdf", "content_location": location}
    )
    second = Recordset(env, Document).create(
        {"name": "b.pdf", "content_type": "pdf", "content_location": location}
    )

    Recordset(env, Document, [first.id]).unlink()
    assert get_filestore().exists(digest)
    Recordset(env, Document, [second.id]).unlink()
    assert not get_filestore().exists(digest)
