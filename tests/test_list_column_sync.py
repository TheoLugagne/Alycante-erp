"""List-column rows regenerated from list page definitions."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from alycante.addons.core.models import CorePageListColumn
from alycante.exceptions import ValidationError
from alycante.http.pages import PageDefinition
from alycante.modules.metadata_sync import sync_pages_and_menus


class _Store:
    def __init__(self) -> None:
        self.rows: dict[int, dict[str, Any]] = {}
        self._next_id = 1

    def add(self, vals: dict[str, Any]) -> int:
        row_id = self._next_id
        self._next_id += 1
        self.rows[row_id] = {"id": row_id, **vals}
        return row_id


def _matches(row: dict[str, Any], domain: list[Any]) -> bool:
    for term in domain:
        if not isinstance(term, (tuple, list)) or len(term) != 3:
            continue
        field, operator, value = term
        current = row.get(field)
        if operator == "=" and current != value:
            return False
        if operator == "!=" and current == value:
            return False
        if operator == "in" and current not in value:
            return False
    return True


class _RecordSet:
    def __init__(self, store: _Store, ids: list[int]) -> None:
        self.store = store
        self._ids = ids

    def __bool__(self) -> bool:
        return bool(self._ids)

    def __iter__(self):
        for row_id in self._ids:
            yield _RecordSet(self.store, [row_id])

    @property
    def id(self) -> int:
        if len(self._ids) != 1:
            raise AssertionError(f"expected one record, found {self._ids}")
        return self._ids[0]

    def read(self, fields: list[str]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for row_id in self._ids:
            stored = self.store.rows[row_id]
            item = {"id": row_id}
            for field in fields:
                item[field] = stored.get(field)
            rows.append(item)
        return rows

    def write(self, vals: dict[str, Any]) -> None:
        for row_id in self._ids:
            self.store.rows[row_id].update(vals)

    def unlink(self) -> None:
        for row_id in self._ids:
            self.store.rows.pop(row_id, None)


class _ModelApi:
    def __init__(self, store: _Store) -> None:
        self.store = store

    def search(self, domain: list[Any], limit: int | None = None) -> _RecordSet:
        ids = [
            row_id
            for row_id, row in self.store.rows.items()
            if _matches(row, domain)
        ]
        if limit is not None:
            ids = ids[:limit]
        return _RecordSet(self.store, ids)

    def create(self, vals: dict[str, Any]) -> _RecordSet:
        return _RecordSet(self.store, [self.store.add(dict(vals))])


def _env(stores: dict[str, _Store]) -> MagicMock:
    env = MagicMock()
    env.__getitem__.side_effect = lambda name: _ModelApi(stores[name])
    return env


def _stores() -> dict[str, _Store]:
    return {
        "core.page": _Store(),
        "core.page.list.column": _Store(),
        "core.menu.entry": _Store(),
        "core.model": _Store(),
    }


def _columns_by_field(store: _Store, page_db_id: int) -> dict[str, dict[str, Any]]:
    return {
        row["field_name"]: row
        for row in store.rows.values()
        if row["page_id"] == page_db_id
    }


def _sync(env: MagicMock, pages: list[PageDefinition], addon_names: list[str]) -> None:
    page_registry = MagicMock()
    page_registry.items.return_value = pages
    menu_registry = MagicMock()
    menu_registry.items.return_value = []
    with (
        patch("alycante.modules.metadata_sync.page_registry", page_registry),
        patch("alycante.modules.metadata_sync.view_menu_registry", menu_registry),
    ):
        sync_pages_and_menus(env, addon_names)


def test_core_page_list_column_fields() -> None:
    page_field = CorePageListColumn._fields["page_id"]
    assert CorePageListColumn._name == "core.page.list.column"
    assert CorePageListColumn._table == "core_page_list_column"
    assert page_field.model == "core.page"
    assert page_field.required is True
    assert page_field.ondelete == "cascade"
    assert page_field.index is True
    assert CorePageListColumn._fields["field_name"].required is True
    assert CorePageListColumn._fields["is_hidden"].default is False
    assert CorePageListColumn._fields["sequence"].default == 0
    assert CorePageListColumn._fields["from_definition"].default is False


def test_list_column_pair_must_be_unique() -> None:
    env = MagicMock()
    columns = MagicMock()
    env.__getitem__.return_value = columns

    duplicate = MagicMock()
    duplicate.__bool__.return_value = True
    duplicate.id = 9
    columns.search.return_value = duplicate
    with pytest.raises(ValidationError, match="already a column"):
        CorePageListColumn._validate_unique_pair(env, 3, "name")

    CorePageListColumn._validate_unique_pair(env, 3, "name", exclude_id=9)

    empty = MagicMock()
    empty.__bool__.return_value = False
    columns.search.return_value = empty
    CorePageListColumn._validate_unique_pair(env, 3, "name")


def test_sync_inserts_declared_list_columns_in_order() -> None:
    stores = _stores()
    env = _env(stores)
    task_list = PageDefinition(
        page_id="project.task.list",
        addon="project",
        type="list",
        path="/project/tasks",
        model="project.task",
        fields=["name", "priority"],
    )
    tag_list = PageDefinition(
        page_id="project.tag.list",
        addon="project",
        type="list",
        path="/project/tags",
        model="project.tag",
        fields=["ignored"],
        field_specs=[
            {"name": "title"},
            {"name": " title "},
            {"name": "  "},
            {"name": "body"},
        ],
    )
    task_form = PageDefinition(
        page_id="project.task.form",
        addon="project",
        type="form",
        path="/project/tasks/:id",
        model="project.task",
        fields=["name", "priority"],
    )

    _sync(env, [task_list, tag_list, task_form], ["project"])

    pages = {
        row["page_id"]: row_id
        for row_id, row in stores["core.page"].rows.items()
    }
    task_columns = _columns_by_field(stores["core.page.list.column"], pages["project.task.list"])
    assert list(task_columns) == ["name", "priority"]
    assert task_columns["name"]["sequence"] == 0
    assert task_columns["priority"]["sequence"] == 1
    assert task_columns["name"]["is_hidden"] is False
    assert task_columns["name"]["from_definition"] is True
    assert task_columns["name"]["user_id"] is None
    assert task_columns["name"]["group_id"] is None

    tag_columns = _columns_by_field(stores["core.page.list.column"], pages["project.tag.list"])
    assert [row["field_name"] for row in sorted(tag_columns.values(), key=lambda row: row["sequence"])] == [
        "title",
        "body",
    ]
    assert "ignored" not in tag_columns

    form_id = pages["project.task.form"]
    assert _columns_by_field(stores["core.page.list.column"], form_id) == {}


def test_sync_keeps_user_layout_and_drops_removed_definition_columns() -> None:
    stores = _stores()
    env = _env(stores)
    task_list = PageDefinition(
        page_id="project.task.list",
        addon="project",
        type="list",
        path="/project/tasks",
        model="project.task",
        fields=["name", "priority"],
    )
    _sync(env, [task_list], ["project"])

    page_id = next(iter(stores["core.page"].rows))
    columns = stores["core.page.list.column"]
    by_name = _columns_by_field(columns, page_id)
    by_name["name"]["sequence"] = 5
    by_name["priority"]["is_hidden"] = True
    columns.add(
        {
            "page_id": page_id,
            "field_name": "color",
            "is_hidden": False,
            "sequence": 8,
            "from_definition": False,
        }
    )
    columns.add(
        {
            "page_id": page_id,
            "field_name": "due_date",
            "is_hidden": True,
            "sequence": 4,
            "from_definition": False,
        }
    )

    task_list.fields = ["name", "due_date", "assignee_id"]
    _sync(env, [task_list], ["project"])

    kept = _columns_by_field(columns, page_id)
    assert set(kept) == {"name", "due_date", "assignee_id", "color"}
    assert kept["name"]["sequence"] == 5
    assert kept["name"]["is_hidden"] is False
    assert kept["name"]["from_definition"] is True
    assert kept["due_date"]["sequence"] == 4
    assert kept["due_date"]["is_hidden"] is True
    assert kept["due_date"]["from_definition"] is True
    assert kept["assignee_id"]["sequence"] == 2
    assert kept["assignee_id"]["is_hidden"] is False
    assert kept["assignee_id"]["from_definition"] is True
    assert kept["color"]["sequence"] == 8
    assert kept["color"]["from_definition"] is False


def test_sync_deletes_columns_when_a_page_is_removed() -> None:
    stores = _stores()
    env = _env(stores)
    pages = stores["core.page"]
    columns = stores["core.page.list.column"]
    stale_id = pages.add(
        {
            "page_id": "project.old.list",
            "addon": "project",
            "page_type": "list",
        }
    )
    columns.add(
        {
            "page_id": stale_id,
            "field_name": "name",
            "is_hidden": False,
            "sequence": 0,
            "from_definition": True,
        }
    )
    other_id = pages.add(
        {
            "page_id": "demo.contact.list",
            "addon": "demo",
            "page_type": "list",
        }
    )
    columns.add(
        {
            "page_id": other_id,
            "field_name": "name",
            "is_hidden": False,
            "sequence": 0,
            "from_definition": True,
        }
    )

    task_list = PageDefinition(
        page_id="project.task.list",
        addon="project",
        type="list",
        path="/project/tasks",
        fields=["name"],
    )
    _sync(env, [task_list], ["project"])

    remaining_pages = {row["page_id"] for row in pages.rows.values()}
    assert "project.old.list" not in remaining_pages
    assert "demo.contact.list" in remaining_pages
    assert "project.task.list" in remaining_pages
    remaining_column_pages = {row["page_id"] for row in columns.rows.values()}
    assert stale_id not in remaining_column_pages
    assert other_id in remaining_column_pages
