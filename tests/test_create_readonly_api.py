"""Readonly fields sent to the generic create API are ignored."""

from __future__ import annotations

import re
from typing import Any
from unittest.mock import patch

import pytest
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.filestore import get_filestore
from alycante.http.views import ModelListCreateView
from alycante.orm import Model, fields
from alycante.orm.environments import Environment
from alycante.orm.models import ModelRegistry, Recordset

_IDENT = re.compile(r'"([^"]+)"')


class _Cursor:
    """Minimal in-memory cursor for INSERT and SELECT on one table."""

    def __init__(self) -> None:
        self.rows: dict[int, dict[str, Any]] = {}
        self.next_id = 1
        self._result: list[dict[str, Any]] = []
        self._one: dict[str, Any] | None = None

    def __enter__(self) -> _Cursor:
        return self

    def __exit__(self, *exc: Any) -> bool:
        return False

    def execute(self, query: str, params: Any = None) -> None:
        params = list(params or [])
        compact = " ".join(query.split())
        self._result = []
        self._one = None
        if compact.startswith("INSERT"):
            columns = _IDENT.findall(compact.split("VALUES", 1)[0])[1:]
            values = params[: len(columns)]
            record_id = self.next_id
            self.next_id += 1
            row = {"id": record_id}
            for name, value in zip(columns, values, strict=True):
                row[name] = value
            self.rows[record_id] = row
            self._one = {"id": record_id}
            return
        if compact.startswith("SELECT"):
            columns = _IDENT.findall(compact.split(" FROM ", 1)[0])
            for record_id in sorted(self.rows):
                row = self.rows[record_id]
                self._result.append(
                    {"id": record_id, **{name: row.get(name) for name in columns if name != "id"}}
                )

    def fetchone(self) -> dict[str, Any] | None:
        if self._one is not None:
            return self._one
        return self._result[0] if self._result else None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._result)


class _Connection:
    def __init__(self, cursor: _Cursor) -> None:
        self._cursor = cursor

    def cursor(self) -> _Cursor:
        return self._cursor

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


def _make_model(reg: ModelRegistry) -> type[Model]:
    class Document(Model):
        _name = "test.document"
        _registry = reg
        _table = "test_document"

        name = fields.Char(required=True)
        secret = fields.Char(readonly=True)
        completion_percent = fields.Integer(default=0, readonly=True)
        content_type = fields.Selection(
            [("pdf", "PDF"), ("html", "HTML"), ("markdown", "Markdown"), ("text", "Text")],
            required=True,
        )
        content_html = fields.Html(filestore="content_location")
        content_markdown = fields.Markdown(filestore="content_location")
        content_text = fields.Text(filestore="content_location")
        content_location = fields.Char(readonly=True, index=True)

    reg.resolve_inheritance()
    return Document


class _DocumentCreateView(ModelListCreateView):
    model_name = "test.document"
    fields = ["name"]

    def _authentication_error(self, request: Any) -> None:
        return None


def _env(reg: ModelRegistry, *, su: bool = False) -> tuple[Environment, _Cursor]:
    cursor = _Cursor()
    env = Environment(_Connection(cursor), uid=7, registry=reg, su=su)
    return env, cursor


def test_api_create_ignores_readonly_fields_and_content_location(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    store = get_filestore()
    location = store.relative_path(store.put(b"%PDF-1.4\n"))
    reg = ModelRegistry()
    _make_model(reg)
    env, cursor = _env(reg)

    request = APIRequestFactory().post(
        "/api/test/documents/",
        {
            "name": "Report",
            "secret": "hacked",
            "completion_percent": 90,
            "content_type": "pdf",
            "content_location": location,
        },
        format="json",
    )
    with patch("alycante.http.views.get_env", return_value=env):
        response = _DocumentCreateView.as_view()(request)

    assert response.status_code == status.HTTP_201_CREATED
    row = next(iter(cursor.rows.values()))
    assert row["name"] == "Report"
    assert row.get("secret") is None
    assert row.get("completion_percent") != 90
    assert row.get("content_location") is None


def test_api_create_keeps_writeable_fields() -> None:
    reg = ModelRegistry()
    _make_model(reg)
    env, cursor = _env(reg)

    request = APIRequestFactory().post(
        "/api/test/documents/",
        {"name": "Notes", "content_type": "markdown"},
        format="json",
    )
    with patch("alycante.http.views.get_env", return_value=env):
        response = _DocumentCreateView.as_view()(request)

    assert response.status_code == status.HTTP_201_CREATED
    row = next(iter(cursor.rows.values()))
    assert row["name"] == "Notes"
    assert row["content_type"] == "markdown"


def test_sudo_create_still_honours_readonly_fields(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    store = get_filestore()
    location = store.relative_path(store.put(b"%PDF-1.4\n"))
    reg = ModelRegistry()
    _make_model(reg)
    env, cursor = _env(reg, su=True)

    request = APIRequestFactory().post(
        "/api/test/documents/",
        {
            "name": "Imported",
            "completion_percent": 40,
            "content_type": "pdf",
            "content_location": location,
        },
        format="json",
    )
    with patch("alycante.http.views.get_env", return_value=env):
        response = _DocumentCreateView.as_view()(request)

    assert response.status_code == status.HTTP_201_CREATED
    row = next(iter(cursor.rows.values()))
    assert row["completion_percent"] == 40
    assert row["content_location"] == location


def test_internal_orm_create_still_sets_readonly_fields(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    store = get_filestore()
    location = store.relative_path(store.put(b"%PDF-1.4\n"))
    reg = ModelRegistry()
    _make_model(reg)
    env, cursor = _env(reg)

    record = Recordset(env, reg["test.document"]).create(
        {
            "name": "Internal",
            "completion_percent": 55,
            "content_type": "pdf",
            "content_location": location,
        }
    )

    assert record.ids == (1,)
    row = cursor.rows[1]
    assert row["completion_percent"] == 55
    assert row["content_location"] == location

def test_api_batch_create_ignores_readonly_fields() -> None:
    reg = ModelRegistry()
    _make_model(reg)
    env, cursor = _env(reg)

    request = APIRequestFactory().post(
        "/api/test/documents/",
        [
            {"name": "One", "secret": "a", "content_type": "markdown"},
            {"name": "Two", "secret": "b", "content_type": "markdown"},
        ],
        format="json",
    )
    with patch("alycante.http.views.get_env", return_value=env):
        response = _DocumentCreateView.as_view()(request)

    assert response.status_code == status.HTTP_201_CREATED
    assert [row["name"] for row in cursor.rows.values()] == ["One", "Two"]
    assert all(row.get("secret") is None for row in cursor.rows.values())
