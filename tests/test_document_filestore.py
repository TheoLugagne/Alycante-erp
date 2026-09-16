"""Document CRUD against the filestore (document.document)."""

from __future__ import annotations

from pathlib import Path

import pytest

from alycante.addons.document.models.Document import Document as RealDocument
from alycante.addons.document.models.SlashCommand import SlashCommand
from alycante.addons.workspace.controllers.workspace_api import DOCUMENT_COPY_FIELDS
from alycante.filestore import checksum, get_filestore
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset
from alycante.orm.tables import TableManager
from alycante.tools.wikilinks import extract_linked_page_names
from tests.test_orm_filestore import _make_env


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

    reg.resolve_inheritance()
    return Document


def test_document_model_declares_filestore_fields() -> None:
    for name in ("content_html", "content_markdown", "content_text"):
        field = RealDocument._fields[name]
        assert field.filestore == "content_location"
        assert field.store is False
    location = RealDocument._fields["content_location"]
    assert location.store is True
    assert location.readonly is True
    assert location.index is True


def test_document_sql_has_location_not_content_columns() -> None:
    columns = TableManager()._column_definitions(RealDocument)
    joined = " ".join(columns)
    assert '"content_html"' not in joined
    assert '"content_markdown"' not in joined
    assert '"content_text"' not in joined
    assert '"content_location"' in joined
    assert '"content_type"' in joined
    assert '"name"' in joined


def test_slash_command_content_stays_sql_text() -> None:
    for name in ("content_html", "content_markdown", "content_text"):
        field = SlashCommand._fields[name]
        assert not field.filestore
        assert field.store is True
    columns = TableManager()._column_definitions(SlashCommand)
    joined = " ".join(columns)
    assert '"content_html"' in joined
    assert '"content_markdown"' in joined
    assert '"content_text"' in joined


def test_document_create_read_write_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Document).create(
        {
            "name": "Hello",
            "content_type": "markdown",
            "content_markdown": "# Title",
        }
    )
    row = tables["document_document"][created.id]
    assert "content_html" not in row
    assert "content_markdown" not in row
    assert "content_text" not in row
    digest = checksum(b"# Title")
    assert row["content_location"] == f"{digest[:2]}/{digest}"
    assert get_filestore().get(digest) == b"# Title"

    env.cache = {}
    rows = Recordset(env, Document, [created.id]).read()
    assert rows[0]["content_type"] == "markdown"
    assert rows[0]["content_markdown"] == "# Title"
    assert rows[0]["content_html"] is None
    assert rows[0]["content_text"] is None

    Recordset(env, Document, [created.id]).write(
        {"content_type": "text", "content_text": "plain", "content_markdown": None}
    )
    text_digest = checksum(b"plain")
    assert tables["document_document"][created.id]["content_location"] == (
        f"{text_digest[:2]}/{text_digest}"
    )
    assert get_filestore().exists(text_digest)
    assert not get_filestore().exists(digest)

    empty = Recordset(env, Document).create(
        {"name": "Empty", "content_type": "markdown", "content_markdown": ""}
    )
    assert tables["document_document"][empty.id]["content_location"] is None
    env.cache = {}
    empty_rows = Recordset(env, Document, [empty.id]).read(
        ["content_type", "content_markdown", "content_html"]
    )
    assert empty_rows[0]["content_markdown"] == ""
    assert empty_rows[0]["content_html"] is None


def test_document_duplicate_shares_filestore_location(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, tables = _make_env(reg)

    source = Recordset(env, Document).create(
        {
            "name": "Page",
            "content_type": "markdown",
            "content_markdown": "Hello",
        }
    )
    env.cache = {}
    copy_fields = [
        name
        for name in DOCUMENT_COPY_FIELDS
        if name in Document._fields
    ]
    source_row = Recordset(env, Document, [source.id]).read(copy_fields)[0]
    duplicate = Recordset(env, Document).create(
        {
            **{field: source_row.get(field) for field in copy_fields},
            "name": "Page (Copy)",
        }
    )
    digest = checksum(b"Hello")
    location = f"{digest[:2]}/{digest}"
    assert tables["document_document"][source.id]["content_location"] == location
    assert tables["document_document"][duplicate.id]["content_location"] == location
    assert get_filestore().get(digest) == b"Hello"

    env.cache = {}
    dup_rows = Recordset(env, Document, [duplicate.id]).read(
        ["name", "content_type", "content_html", "content_markdown", "content_text"]
    )
    assert dup_rows[0]["content_markdown"] == "Hello"
    assert dup_rows[0]["content_html"] is None


def test_document_wikilinks_read_from_filestore(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Document = _make_document_model(reg)
    env, _tables = _make_env(reg)

    created = Recordset(env, Document).create(
        {
            "name": "Source",
            "content_type": "markdown",
            "content_markdown": "Go to [[Target]] and @Mention",
        }
    )
    env.cache = {}
    rows = Recordset(env, Document, [created.id]).read(
        ["content_type", "content_html", "content_markdown", "content_text"]
    )
    row = rows[0]
    content = row["content_markdown"] or ""
    assert extract_linked_page_names(content, row["content_type"]) == [
        "Mention",
        "Target",
    ]
