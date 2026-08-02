"""Integration tests for workspace template seed data."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.modules.data_loader import load_manifest_data_file
from alycante.modules.registry import _purge_addon_modules, discover_addons, load_addon
from alycante.orm.environments import Environment
from alycante.orm.models import ModelRegistry, Recordset


def _matches_domain(row: dict[str, Any], domain: list[Any]) -> bool:
    for term in domain:
        if not isinstance(term, (list, tuple)) or len(term) != 3:
            continue
        field, operator, value = term
        if operator != "=":
            raise NotImplementedError(f"Unsupported domain operator: {operator!r}")
        if row.get(field) != value:
            return False
    return True


def _make_seed_env(reg: ModelRegistry) -> tuple[Environment, dict[str, dict[int, dict[str, Any]]], list[int]]:
    store: dict[str, dict[int, dict[str, Any]]] = {}
    next_id = [0]

    def allocate_id() -> int:
        next_id[0] += 1
        return next_id[0]

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            pass

        def fetchone(self) -> dict[str, int]:
            return {"id": allocate_id()}

        def fetchall(self) -> list[dict[str, Any]]:
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = Environment(mock_cr, uid=1, registry=reg)

    def model_create(model_name: str):
        def create(vals: dict[str, Any] | list[dict[str, Any]]) -> Recordset:
            vals_list = vals if isinstance(vals, list) else [vals]
            created_ids: list[int] = []
            table_store = store.setdefault(model_name, {})
            for row in vals_list:
                record_id = allocate_id()
                table_store[record_id] = {"id": record_id, **row}
                created_ids.append(record_id)
            model_cls = reg[model_name]
            return Recordset(env, model_cls, tuple(created_ids))

        return create

    def browse(model_name: str, record_id: int | tuple[int, ...]):
        model_cls = reg[model_name]
        if isinstance(record_id, tuple):
            ids = record_id
        else:
            ids = (record_id,)
        return Recordset(env, model_cls, ids)

    def exists(recordset: Recordset) -> Recordset:
        table_store = store.get(recordset._model._name, {})
        existing_ids = tuple(record_id for record_id in recordset.ids if record_id in table_store)
        return Recordset(recordset.env, recordset._model, existing_ids)

    def read(recordset: Recordset, field_names: list[str] | None = None):
        table_store = store.get(recordset._model._name, {})
        rows = []
        for record_id in recordset.ids:
            row = dict(table_store.get(record_id, {"id": record_id}))
            if field_names is not None:
                row = {name: row.get(name) for name in field_names}
            rows.append(row)
        return rows

    def search(
        recordset: Recordset,
        domain: list[Any] | None = None,
        limit: int | None = None,
        offset: int = 0,
        order: str | None = None,
    ) -> Recordset:
        model_name = recordset._model._name
        table_store = store.get(model_name, {})
        matching_ids = [
            record_id
            for record_id, row in table_store.items()
            if _matches_domain(row, domain or [])
        ]
        if offset:
            matching_ids = matching_ids[offset:]
        if limit is not None:
            matching_ids = matching_ids[:limit]
        return Recordset(recordset.env, recordset._model, tuple(matching_ids))

    for model_name, model_cls in reg.items():
        def patched_create(
            _self,
            vals: dict[str, Any] | list[dict[str, Any]],
            *,
            _model_name: str = model_name,
        ) -> Recordset:
            return model_create(_model_name)(vals)

        model_cls.create = patched_create  # type: ignore[method-assign]

        def patched_browse(
            record_id: int | tuple[int, ...],
            *,
            _model_name: str = model_name,
        ):
            return browse(_model_name, record_id)

        model_cls.browse = classmethod(patched_browse)  # type: ignore[method-assign]

    original_exists = Recordset.exists
    original_read = Recordset.read
    original_search = Recordset.search

    def patched_exists(self: Recordset) -> Recordset:
        if self._model._name in store:
            return exists(self)
        return original_exists(self)

    def patched_read(
        self: Recordset,
        field_names: list[str] | None = None,
        *,
        load: str | None = None,
    ) -> list[dict[str, Any]]:
        if self._model._name in store:
            return read(self, field_names)
        return original_read(self, field_names, load=load)

    def patched_search(
        self: Recordset,
        domain: list[Any] | None = None,
        limit: int | None = None,
        offset: int = 0,
        order: str | None = None,
    ) -> Recordset:
        if self._model._name in store:
            return search(self, domain, limit, offset, order)
        return original_search(self, domain, limit, offset, order)

    Recordset.exists = patched_exists  # type: ignore[method-assign]
    Recordset.read = patched_read  # type: ignore[method-assign]
    Recordset.search = patched_search  # type: ignore[method-assign]

    return env, store, next_id


@pytest.fixture
def workspace_registry() -> ModelRegistry:
    for slug in ("workspace", "document", "core"):
        _purge_addon_modules(slug)

    registry = ModelRegistry()
    loaded: set[str] = set()
    for slug in discover_addons(["core", "document", "workspace"]):
        load_addon(slug, registry=registry, load_http=False, _loaded=loaded)
    return registry


def test_workspace_templates_yaml_loads_document_and_template(workspace_registry: ModelRegistry) -> None:
    env, store, _next_id = _make_seed_env(workspace_registry)

    load_manifest_data_file(env, "workspace", "data/templates.yaml")

    documents = store["document.document"]
    templates = store["workspace.template"]

    assert len(documents) == 1
    assert len(templates) == 1

    document = next(iter(documents.values()))
    template = next(iter(templates.values()))

    assert document["name"] == "Blank page"
    assert document["content_type"] == "markdown"
    assert document["content_markdown"] == ""
    assert document["is_template"] is True
    assert document.get("workspace_id") is None
    assert document["yaml_ref"] == "document.document_workspace_blank_page_document"

    assert template["name"] == "Blank page"
    assert template["is_global"] is True
    assert template["is_default"] is True
    assert template["source_document_id"] == document["id"]
    assert template.get("workspace_id") is None
    assert template["yaml_ref"] == "workspace.template_blank_page"
