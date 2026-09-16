"""Tests for ORM ``filestore=`` fields persisted via a location column."""

from __future__ import annotations

import re
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from alycante.exceptions import AlycanteError, ValidationError
from alycante.filestore import checksum, get_filestore
from alycante.http.metadata import resolve_page_field_names
from alycante.orm import Model, fields
from alycante.orm.commands import (
    _all_readable_field_names,
    _prepare_values,
    _split_values,
)
from alycante.orm.domains import build_domain_query
from alycante.orm.models import ModelRegistry, Recordset
from alycante.orm.filestore import migrate_legacy_filestore_columns
from alycante.orm.tables import TableManager
from alycante.tools.html_sanitize import sanitize_html


_IDENT = re.compile(r'"([^"]+)"')


def _quoted(query: str) -> list[str]:
    return _IDENT.findall(query)


def _make_note_model(reg: ModelRegistry) -> type[Model]:
    class Note(Model):
        _name = "test.note"
        _registry = reg
        _table = "test_note"

        name = fields.Char()
        content_type = fields.Selection(
            [("html", "HTML"), ("markdown", "Markdown"), ("text", "Text")],
            required=True,
        )
        content_html = fields.Html(filestore="content_location")
        content_markdown = fields.Markdown(filestore="content_location")
        content_text = fields.Text(filestore="content_location")
        content_location = fields.Char(readonly=True, index=True)

    reg.resolve_inheritance()
    return Note


class MemoryCursor:
    """Minimal SQL cursor over an in-memory table store."""

    def __init__(self, tables: dict[str, dict[int, dict[str, Any]]], next_id: list[int]) -> None:
        self.tables = tables
        self.next_id = next_id
        self._result: list[dict[str, Any]] = []
        self._one: dict[str, Any] | None = None

    def execute(self, query: str, params: Any = None) -> None:
        params = list(params or [])
        compact = " ".join(query.split())
        self._result = []
        self._one = None

        if compact.startswith("INSERT"):
            table = _quoted(compact)[0]
            columns = _quoted(compact.split("VALUES", 1)[0])[1:]
            values = params[: len(columns)]
            record_id = self.next_id[0]
            self.next_id[0] += 1
            row = {"id": record_id}
            for name, value in zip(columns, values, strict=True):
                row[name] = value
            self.tables.setdefault(table, {})[record_id] = row
            self._one = {"id": record_id}
            return

        if compact.startswith("UPDATE"):
            table = _quoted(compact)[0]
            set_part, where_part = compact.split(" WHERE ", 1)
            assignments = _quoted(set_part.split(" SET ", 1)[1])
            n_assign = len(assignments)
            assign_values = params[:n_assign]
            ids = [int(value) for value in params[n_assign:]]
            for record_id in ids:
                row = self.tables.setdefault(table, {}).get(record_id)
                if row is None:
                    continue
                for name, value in zip(assignments, assign_values, strict=True):
                    row[name] = value
            return

        if compact.startswith("DELETE"):
            table = _quoted(compact)[0]
            ids = {int(value) for value in params}
            table_rows = self.tables.setdefault(table, {})
            for record_id in list(table_rows):
                if record_id in ids:
                    del table_rows[record_id]
            return

        if "COUNT(*)" in compact:
            column = _quoted(compact)[0]
            table = _quoted(compact.split(" FROM ", 1)[1])[0]
            wanted = set(params)
            counts: dict[str, int] = {}
            for row in self.tables.get(table, {}).values():
                loc = row.get(column)
                if loc in wanted:
                    counts[loc] = counts.get(loc, 0) + 1
            self._result = [{"loc": loc, "n": n} for loc, n in counts.items()]
            return

        if compact.startswith("SELECT"):
            table = _quoted(compact.split(" FROM ", 1)[1])[0]
            select_part = compact.split(" FROM ", 1)[0]
            columns = _quoted(select_part)
            ids = [int(value) for value in params]
            rows = []
            for record_id in sorted(ids):
                row = self.tables.get(table, {}).get(record_id)
                if row is None:
                    continue
                item = {"id": record_id}
                for name in columns:
                    if name == "id":
                        continue
                    item[name] = row.get(name)
                rows.append(item)
            self._result = rows
            return

    def fetchone(self) -> dict[str, Any] | None:
        if self._one is not None:
            return self._one
        if self._result:
            return self._result[0]
        return None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._result)


def _make_env(reg: ModelRegistry) -> tuple[Any, dict[str, dict[int, dict[str, Any]]]]:
    tables: dict[str, dict[int, dict[str, Any]]] = {}
    next_id = [1]
    cursor = MemoryCursor(tables, next_id)
    env = MagicMock()
    env.cr.cursor.return_value.__enter__.return_value = cursor
    env.uid = 1
    env.registry = reg
    env.cache = {}
    env.__getitem__.side_effect = lambda name: Recordset(env, reg[name])
    return env, tables


def test_filestore_flag_forces_store_false() -> None:
    field = fields.Html(filestore="content_location", store=True)
    assert field.filestore == "content_location"
    assert field.store is False
    assert field.readonly is False


def test_filestore_copy_preserves_flag() -> None:
    field = fields.Markdown(filestore="content_location")
    copied = field.copy()
    assert copied.filestore == "content_location"
    assert copied.store is False


def test_filestore_fields_have_no_sql_column() -> None:
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    columns = TableManager()._column_definitions(Note)
    joined = " ".join(columns)
    assert '"content_html"' not in joined
    assert '"content_markdown"' not in joined
    assert '"content_text"' not in joined
    assert '"content_location"' in joined
    assert '"content_type"' in joined


def test_html_without_filestore_still_has_sql_column() -> None:
    reg = ModelRegistry()

    class Article(Model):
        _name = "test.article"
        _registry = reg
        _table = "test_article"

        body_html = fields.Html()
        body_md = fields.Markdown()

    reg.resolve_inheritance()
    columns = TableManager()._column_definitions(Article)
    joined = " ".join(columns)
    assert '"body_html"' in joined
    assert '"body_md"' in joined


def test_split_values_skips_filestore_logical_and_location() -> None:
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    local, _, _ = _split_values(
        Note,
        {
            "name": "Doc",
            "content_type": "markdown",
            "content_markdown": "# Hi",
            "content_location": "ab/should-be-ignored",
        },
        create=True,
    )
    assert local == {"name": "Doc", "content_type": "markdown"}
    assert "content_markdown" not in local
    assert "content_location" not in local


def test_prepare_values_skips_filestore_logical_fields() -> None:
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    recordset = Recordset(None, Note)  # type: ignore[arg-type]
    prepared = _prepare_values(
        recordset,
        {
            "name": "Doc",
            "content_type": "markdown",
            "content_markdown": "# Hi",
            "content_location": "ab/ignored",
        },
        create=True,
    )
    assert prepared == {"name": "Doc", "content_type": "markdown"}


def test_resolve_page_field_names_includes_filestore_fields() -> None:
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    resolved = resolve_page_field_names(
        Note,
        ["name", "content_html", "content_markdown", "content_text"],
    )
    assert "content_html" in resolved
    assert "content_markdown" in resolved
    assert "content_text" in resolved


def test_all_readable_field_names_includes_filestore_fields() -> None:
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    recordset = Recordset(None, Note)  # type: ignore[arg-type]
    readable = _all_readable_field_names(recordset)
    assert "content_html" in readable
    assert "content_markdown" in readable
    assert "content_text" in readable
    assert "content_location" in readable


def test_invalid_filestore_target_raises() -> None:
    reg = ModelRegistry()

    class Broken(Model):
        _name = "test.broken"
        _registry = reg

        body = fields.Html(filestore="missing_location")

    with pytest.raises(AlycanteError, match="does not refer"):
        reg.resolve_inheritance()


def test_create_read_write_roundtrip(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {"name": "Hello", "content_type": "markdown", "content_markdown": "# Title"}
    )
    row = tables["test_note"][created.id]
    assert row["content_type"] == "markdown"
    assert "content_markdown" not in row
    location = row["content_location"]
    assert location
    digest = checksum("# Title".encode())
    assert location == f"{digest[:2]}/{digest}"
    assert get_filestore().get(digest) == b"# Title"

    env.cache = {}
    rows = Recordset(env, Note, [created.id]).read(
        ["name", "content_type", "content_html", "content_markdown", "content_text"]
    )
    assert rows == [
        {
            "id": created.id,
            "name": "Hello",
            "content_type": "markdown",
            "content_html": None,
            "content_markdown": "# Title",
            "content_text": None,
        }
    ]


def test_create_empty_body_stores_null_location(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {"name": "Empty", "content_type": "markdown", "content_markdown": ""}
    )
    assert tables["test_note"][created.id]["content_location"] is None

    env.cache = {}
    rows = Recordset(env, Note, [created.id]).read(["content_markdown", "content_html"])
    assert rows[0]["content_markdown"] == ""
    assert rows[0]["content_html"] is None


def test_write_updates_location_and_deletes_old_file(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {"name": "Doc", "content_type": "markdown", "content_markdown": "old body"}
    )
    old_digest = checksum(b"old body")
    assert get_filestore().exists(old_digest)

    Recordset(env, Note, [created.id]).write(
        {"content_type": "markdown", "content_markdown": "new body"}
    )
    new_digest = checksum(b"new body")
    assert tables["test_note"][created.id]["content_location"] == (
        f"{new_digest[:2]}/{new_digest}"
    )
    assert get_filestore().exists(new_digest)
    assert not get_filestore().exists(old_digest)


def test_write_convert_html_releases_markdown_file(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {"name": "Doc", "content_type": "markdown", "content_markdown": "# Title"}
    )
    old_digest = checksum(b"# Title")

    Recordset(env, Note, [created.id]).write(
        {
            "content_type": "html",
            "content_html": "<h1>Title</h1>",
            "content_markdown": None,
            "content_text": None,
        }
    )
    html_digest = checksum(b"<h1>Title</h1>")
    assert tables["test_note"][created.id]["content_location"] == (
        f"{html_digest[:2]}/{html_digest}"
    )
    assert get_filestore().exists(html_digest)
    assert not get_filestore().exists(old_digest)

    env.cache = {}
    rows = Recordset(env, Note, [created.id]).read(
        ["content_type", "content_html", "content_markdown"]
    )
    assert rows[0]["content_type"] == "html"
    assert rows[0]["content_html"] == "<h1>Title</h1>"
    assert rows[0]["content_markdown"] is None


def test_unlink_deletes_file_when_unreferenced(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, _tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {"name": "Doc", "content_type": "markdown", "content_markdown": "solo"}
    )
    digest = checksum(b"solo")
    assert get_filestore().exists(digest)
    Recordset(env, Note, [created.id]).unlink()
    assert not get_filestore().exists(digest)


def test_unlink_keeps_file_when_shared(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    first = Recordset(env, Note).create(
        {"name": "A", "content_type": "markdown", "content_markdown": "shared"}
    )
    second = Recordset(env, Note).create(
        {"name": "B", "content_type": "markdown", "content_markdown": "shared"}
    )
    digest = checksum(b"shared")
    assert tables["test_note"][first.id]["content_location"] == (
        tables["test_note"][second.id]["content_location"]
    )
    Recordset(env, Note, [first.id]).unlink()
    assert get_filestore().exists(digest)
    Recordset(env, Note, [second.id]).unlink()
    assert not get_filestore().exists(digest)


def test_write_keeps_shared_file_when_other_row_still_points_to_it(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, _tables = _make_env(reg)

    first = Recordset(env, Note).create(
        {"name": "A", "content_type": "markdown", "content_markdown": "shared"}
    )
    Recordset(env, Note).create(
        {"name": "B", "content_type": "markdown", "content_markdown": "shared"}
    )
    digest = checksum(b"shared")
    Recordset(env, Note, [first.id]).write(
        {"content_type": "markdown", "content_markdown": "changed"}
    )
    assert get_filestore().exists(digest)
    assert get_filestore().exists(checksum(b"changed"))


def test_read_missing_file_returns_empty_string(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {"name": "Doc", "content_type": "markdown", "content_markdown": "gone"}
    )
    digest = checksum(b"gone")
    get_filestore().delete(digest)
    env.cache = {}
    with caplog.at_level("WARNING", logger="alycante.orm.filestore"):
        rows = Recordset(env, Note, [created.id]).read(["content_markdown"])
    assert rows[0]["content_markdown"] == ""
    assert tables["test_note"][created.id]["content_location"]
    assert "Missing filestore file" in caplog.text


def test_domain_equals_hashes_without_writing(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)

    query = build_domain_query([("content_markdown", "=", "# Title")], Note)
    digest = checksum(b"# Title")
    location = f"{digest[:2]}/{digest}"
    assert query.where_sql == '__main."content_location" = %s'
    assert query.params == [location]
    store_root = tmp_path / "testdb"
    assert not store_root.exists() or not any(store_root.rglob("*"))


def test_domain_equals_empty_is_null() -> None:
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    query = build_domain_query([("content_markdown", "=", "")], Note)
    assert query.where_sql == '__main."content_location" IS NULL'
    assert query.params == []


def test_domain_ilike_rejected() -> None:
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    with pytest.raises(ValidationError, match="Unsupported domain operator"):
        build_domain_query([("content_markdown", "ilike", "%Title%")], Note)


def test_write_ignores_user_supplied_content_location(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {
            "name": "Doc",
            "content_type": "markdown",
            "content_markdown": "body",
            "content_location": "ff/deadbeef",
        }
    )
    digest = checksum(b"body")
    assert tables["test_note"][created.id]["content_location"] == f"{digest[:2]}/{digest}"

    Recordset(env, Note, [created.id]).write(
        {"content_location": "aa/should-not-stick", "name": "Renamed"}
    )
    assert tables["test_note"][created.id]["name"] == "Renamed"
    assert tables["test_note"][created.id]["content_location"] == f"{digest[:2]}/{digest}"


def test_html_filestore_sanitizes_before_put(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    Note = _make_note_model(reg)
    env, tables = _make_env(reg)

    created = Recordset(env, Note).create(
        {
            "name": "Doc",
            "content_type": "html",
            "content_html": '<p>Safe</p><script>alert("xss")</script>',
        }
    )
    location = tables["test_note"][created.id]["content_location"]
    digest = location.split("/", 1)[1]
    stored = get_filestore().get(digest)
    assert stored is not None
    assert b"<script" not in stored
    assert b"Safe" in stored


_LEGACY_COLUMNS = {
    "id",
    "name",
    "content_type",
    "content_html",
    "content_markdown",
    "content_text",
    "content_location",
    "create_uid",
    "create_date",
    "write_uid",
    "write_date",
}


class FilestoreMigrateCursor:
    """In-memory cursor for leftover TEXT → filestore migration."""

    def __init__(
        self,
        columns: set[str],
        rows: dict[int, dict[str, Any]],
        executed: list[tuple[str, Any]],
    ) -> None:
        self.columns = set(columns)
        self.rows = rows
        self.executed = executed
        self._result: list[dict[str, Any]] = []

    def execute(self, query: str, params: Any = None) -> None:
        params = list(params or [])
        compact = " ".join(query.split())
        self.executed.append((compact, params))
        self._result = []

        if "information_schema.columns" in compact:
            self._result = [{"column_name": name} for name in sorted(self.columns)]
            return

        if compact.startswith("SELECT"):
            select_part, from_part = compact.split(" FROM ", 1)
            columns = _quoted(select_part)
            where = " WHERE " in from_part
            result: list[dict[str, Any]] = []
            for record_id, row in sorted(self.rows.items()):
                if where:
                    loc = row.get("content_location")
                    if isinstance(loc, str) and loc:
                        continue
                item: dict[str, Any] = {}
                for name in columns:
                    if name == "id":
                        item["id"] = record_id
                    else:
                        item[name] = row.get(name)
                result.append(item)
            self._result = result
            return

        if compact.startswith("UPDATE"):
            set_part, _where_part = compact.split(" WHERE ", 1)
            assignments = _quoted(set_part.split(" SET ", 1)[1])
            record_id = int(params[-1])
            row = self.rows.get(record_id)
            if row is None:
                return
            for name, value in zip(assignments, params[:-1], strict=True):
                row[name] = value
            return

        if "DROP COLUMN" in compact:
            for name in _quoted(compact)[1:]:
                self.columns.discard(name)
            return

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._result)

    def fetchone(self) -> dict[str, Any] | None:
        return self._result[0] if self._result else None


def _make_migrate_env(
    columns: set[str],
    rows: dict[int, dict[str, Any]],
) -> tuple[Any, FilestoreMigrateCursor, list[tuple[str, Any]]]:
    executed: list[tuple[str, Any]] = []
    cursor = FilestoreMigrateCursor(columns, rows, executed)
    cr = MagicMock()
    cr.cursor.return_value.__enter__.return_value = cursor
    return cr, cursor, executed


def test_migrate_legacy_copies_active_text_then_drops_columns(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    _make_note_model(reg)
    html_body = "<p>Hello</p>"
    md_body = "# Title"
    text_body = "plain"
    rows = {
        1: {
            "content_type": "html",
            "content_html": html_body,
            "content_markdown": "ignored markdown",
            "content_text": None,
            "content_location": None,
        },
        2: {
            "content_type": "markdown",
            "content_html": "<p>ignored</p>",
            "content_markdown": md_body,
            "content_text": None,
            "content_location": None,
        },
        3: {
            "content_type": "text",
            "content_html": None,
            "content_markdown": None,
            "content_text": text_body,
            "content_location": None,
        },
        4: {
            "content_type": "markdown",
            "content_html": None,
            "content_markdown": "",
            "content_text": None,
            "content_location": None,
        },
        5: {
            "content_type": "markdown",
            "content_html": None,
            "content_markdown": "already on disk",
            "content_text": None,
            "content_location": "aa/already-migrated",
        },
    }
    cr, cursor, executed = _make_migrate_env(_LEGACY_COLUMNS, rows)

    migrate_legacy_filestore_columns(reg, cr)

    html_digest = checksum(html_body.encode())
    md_digest = checksum(md_body.encode())
    text_digest = checksum(text_body.encode())
    store = get_filestore()
    assert rows[1]["content_location"] == f"{html_digest[:2]}/{html_digest}"
    assert rows[2]["content_location"] == f"{md_digest[:2]}/{md_digest}"
    assert rows[3]["content_location"] == f"{text_digest[:2]}/{text_digest}"
    assert rows[4]["content_location"] is None
    assert rows[5]["content_location"] == "aa/already-migrated"
    assert store.get(html_digest) == html_body.encode()
    assert store.get(md_digest) == md_body.encode()
    assert store.get(text_digest) == text_body.encode()
    assert store.get(checksum(b"ignored markdown")) is None
    assert "content_html" not in cursor.columns
    assert "content_markdown" not in cursor.columns
    assert "content_text" not in cursor.columns
    assert "content_location" in cursor.columns
    drop_queries = [query for query, _ in executed if "DROP COLUMN" in query]
    assert len(drop_queries) == 1
    assert '"content_html"' in drop_queries[0]
    assert '"content_markdown"' in drop_queries[0]
    assert '"content_text"' in drop_queries[0]


def test_migrate_legacy_is_noop_when_text_columns_already_dropped() -> None:
    reg = ModelRegistry()
    _make_note_model(reg)
    columns = {
        "id",
        "name",
        "content_type",
        "content_location",
        "create_uid",
        "create_date",
        "write_uid",
        "write_date",
    }
    rows = {
        1: {
            "content_type": "markdown",
            "content_location": "ab/already",
        }
    }
    cr, _cursor, executed = _make_migrate_env(columns, rows)

    migrate_legacy_filestore_columns(reg, cr)

    assert rows[1]["content_location"] == "ab/already"
    assert not any("DROP COLUMN" in query for query, _ in executed)
    assert not any(
        query.startswith("SELECT") and "information_schema" not in query
        for query, _ in executed
    )


def test_migrate_legacy_deduplicates_identical_bodies(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    _make_note_model(reg)
    rows = {
        1: {
            "content_type": "markdown",
            "content_html": None,
            "content_markdown": "shared",
            "content_text": None,
            "content_location": None,
        },
        2: {
            "content_type": "markdown",
            "content_html": None,
            "content_markdown": "shared",
            "content_text": None,
            "content_location": None,
        },
    }
    cr, _cursor, _executed = _make_migrate_env(_LEGACY_COLUMNS, rows)

    migrate_legacy_filestore_columns(reg, cr)

    digest = checksum(b"shared")
    location = f"{digest[:2]}/{digest}"
    assert rows[1]["content_location"] == location
    assert rows[2]["content_location"] == location
    assert get_filestore().get(digest) == b"shared"


def test_migrate_legacy_sanitizes_html_before_put(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    reg = ModelRegistry()
    _make_note_model(reg)
    raw = '<p>Safe</p><script>alert("xss")</script>'
    rows = {
        1: {
            "content_type": "html",
            "content_html": raw,
            "content_markdown": None,
            "content_text": None,
            "content_location": None,
        }
    }
    cr, _cursor, _executed = _make_migrate_env(_LEGACY_COLUMNS, rows)

    migrate_legacy_filestore_columns(reg, cr)

    expected = sanitize_html(raw).encode()
    digest = checksum(expected)
    assert rows[1]["content_location"] == f"{digest[:2]}/{digest}"
    stored = get_filestore().get(digest)
    assert stored == expected
    assert b"<script" not in stored


def test_migrate_legacy_ignores_html_fields_without_filestore() -> None:
    reg = ModelRegistry()

    class Article(Model):
        _name = "test.article"
        _registry = reg
        _table = "test_article"

        body_html = fields.Html()
        body_md = fields.Markdown()

    reg.resolve_inheritance()
    rows = {
        1: {
            "body_html": "<p>Keep me in SQL</p>",
            "body_md": "# Keep",
        }
    }
    cr, cursor, executed = _make_migrate_env(
        {"id", "body_html", "body_md"},
        rows,
    )

    migrate_legacy_filestore_columns(reg, cr)

    assert rows[1]["body_html"] == "<p>Keep me in SQL</p>"
    assert cursor.columns == {"id", "body_html", "body_md"}
    assert executed == []


def test_sync_registry_runs_legacy_filestore_migration() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            return None

        def fetchall(self) -> list[dict[str, str]]:
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    with patch(
        "alycante.orm.filestore.migrate_legacy_filestore_columns"
    ) as migrate:
        TableManager().sync_registry(reg, mock_cr)
    migrate.assert_called_once_with(reg, mock_cr)
