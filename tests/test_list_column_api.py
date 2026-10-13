"""Column layout API and optional list field selection."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.exceptions import AccessError, AlycanteError
from alycante.http.auth import login_user
from alycante.http.pages import PageDefinition
from alycante.http.views import ModelListCreateView, PageListColumnsView


class _Field:
    def __init__(self, *, store: bool = True, type_name: str = "char") -> None:
        self.store = store
        self._type = type_name


class TaskListView(ModelListCreateView):
    model_name = "project.task"
    fields = ["name", "priority"]


def _attach_session(request, user_id: int = 1) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


def _auth_users() -> MagicMock:
    user = MagicMock()
    user.exists.return_value = user
    user.read.return_value = [{"is_active": True}]
    users = MagicMock()
    users.browse.return_value = user
    return users


def _task_model() -> MagicMock:
    model = MagicMock()
    model._fields = {
        "id": _Field(type_name="integer"),
        "name": _Field(),
        "priority": _Field(type_name="selection"),
        "description": _Field(type_name="text"),
        "line_ids": _Field(type_name="one2many"),
        "computed": _Field(store=False),
    }
    return model


def _list_env(model: MagicMock) -> MagicMock:
    users = _auth_users()
    env = MagicMock()
    env.sudo.return_value = env
    env.__getitem__.side_effect = lambda name: users if name == "core.users" else model
    return env


def test_list_get_keeps_page_fields_without_query() -> None:
    model = _task_model()
    records = MagicMock()
    records.read.return_value = []
    model.search.return_value = records
    request = APIRequestFactory().get("/api/project/tasks/")
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_list_env(model)):
        response = TaskListView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    records.read.assert_called_once_with(
        ["name", "priority"],
        expand_relational=True,
    )


def test_list_get_adds_extra_real_fields_from_query() -> None:
    model = _task_model()
    records = MagicMock()
    records.read.return_value = [{"id": 1, "name": "Task", "description": "Notes"}]
    model.search.return_value = records
    request = APIRequestFactory().get(
        "/api/project/tasks/",
        {"fields": "description,missing,name,line_ids,computed"},
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_list_env(model)):
        response = TaskListView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    records.read.assert_called_once_with(
        ["name", "priority", "description", "line_ids", "computed"],
        expand_relational=True,
    )


def test_list_get_accepts_repeated_fields_query() -> None:
    model = _task_model()
    records = MagicMock()
    records.read.return_value = []
    model.search.return_value = records
    request = APIRequestFactory().get(
        "/api/project/tasks/?fields=description&fields=computed",
    )
    _attach_session(request)

    with patch("alycante.http.views.get_env", return_value=_list_env(model)):
        response = TaskListView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    records.read.assert_called_once_with(
        ["name", "priority", "description", "computed"],
        expand_relational=True,
    )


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

    def search(
        self,
        domain: list[Any],
        limit: int | None = None,
        order: str | None = None,
    ) -> _RecordSet:
        ids = [
            row_id
            for row_id, row in self.store.rows.items()
            if _matches(row, domain)
        ]
        if order:
            ids.sort(key=lambda row_id: (
                self.store.rows[row_id].get("sequence", 0),
                row_id,
            ))
        if limit is not None:
            ids = ids[:limit]
        return _RecordSet(self.store, ids)

    def browse(self, record_id: int) -> _RecordSet:
        return _RecordSet(self.store, [record_id])

    def create(self, vals: dict[str, Any]) -> _RecordSet:
        return _RecordSet(self.store, [self.store.add(dict(vals))])


class _PageRegistry:
    def __init__(self, pages: dict[str, PageDefinition]) -> None:
        self.pages = pages

    def get(self, page_id: str) -> PageDefinition:
        try:
            return self.pages[page_id]
        except KeyError as exc:
            raise AlycanteError(f"Page {page_id!r} is not registered.") from exc


def _list_page() -> PageDefinition:
    return PageDefinition(
        page_id="project.task.list",
        addon="project",
        type="list",
        path="/project/tasks",
        model="project.task",
        fields=["name", "priority"],
    )


def _column_env(stores: dict[str, _Store]) -> MagicMock:
    users = _auth_users()
    model_cls = _task_model()
    env = MagicMock()
    env.uid = 1
    env.sudo.return_value = env
    env.registry = {"project.task": model_cls}

    def getitem(name: str):
        if name == "core.users":
            return users
        return _ModelApi(stores[name])

    env.__getitem__.side_effect = getitem
    return env


def _stores() -> dict[str, _Store]:
    return {
        "core.page": _Store(),
        "core.page.list.column": _Store(),
    }


def _call_columns(method: str, page_id: str, *, body: Any = None, env: MagicMock, pages: dict[str, PageDefinition]):
    factory = APIRequestFactory()
    if method == "GET":
        request = factory.get(f"/api/pages/{page_id}/columns/")
    else:
        request = factory.put(
            f"/api/pages/{page_id}/columns/",
            body,
            format="json",
        )
    _attach_session(request)
    with (
        patch("alycante.http.views.get_env", return_value=env),
        patch("alycante.http.pages.page_registry", _PageRegistry(pages)),
        patch("alycante.orm.access.check_access"),
    ):
        return PageListColumnsView.as_view()(request, page_id=page_id)


def test_get_columns_returns_stored_rows_in_sequence() -> None:
    stores = _stores()
    page_db_id = stores["core.page"].add({"page_id": "project.task.list"})
    stores["core.page.list.column"].add(
        {
            "page_id": page_db_id,
            "field_name": "priority",
            "is_hidden": True,
            "sequence": 5,
            "from_definition": True,
        }
    )
    stores["core.page.list.column"].add(
        {
            "page_id": page_db_id,
            "field_name": "name",
            "is_hidden": False,
            "sequence": 0,
            "from_definition": True,
        }
    )
    page = _list_page()

    response = _call_columns(
        "GET",
        page.page_id,
        env=_column_env(stores),
        pages={page.page_id: page},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data == [
        {
            "id": 2,
            "field_name": "name",
            "is_hidden": False,
            "sequence": 0,
            "from_definition": True,
        },
        {
            "id": 1,
            "field_name": "priority",
            "is_hidden": True,
            "sequence": 5,
            "from_definition": True,
        },
    ]


def test_get_columns_is_empty_until_the_page_row_exists() -> None:
    page = _list_page()
    response = _call_columns(
        "GET",
        page.page_id,
        env=_column_env(_stores()),
        pages={page.page_id: page},
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.data == []


def test_get_columns_requires_authentication() -> None:
    request = APIRequestFactory().get("/api/pages/project.task.list/columns/")
    request.session = SessionStore()
    response = PageListColumnsView.as_view()(request, page_id="project.task.list")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_get_columns_returns_404_for_unknown_page() -> None:
    response = _call_columns(
        "GET",
        "missing.list",
        env=_column_env(_stores()),
        pages={},
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "missing.list" in response.data["error"]


def test_get_columns_rejects_non_list_pages() -> None:
    page = PageDefinition(
        page_id="project.task.form",
        addon="project",
        type="form",
        path="/project/tasks/<id>",
        model="project.task",
        fields=["name"],
    )
    response = _call_columns(
        "GET",
        page.page_id,
        env=_column_env(_stores()),
        pages={page.page_id: page},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_get_columns_returns_403_without_model_read_access() -> None:
    page = _list_page()
    request = APIRequestFactory().get(f"/api/pages/{page.page_id}/columns/")
    _attach_session(request)
    with (
        patch("alycante.http.views.get_env", return_value=_column_env(_stores())),
        patch("alycante.http.pages.page_registry", _PageRegistry({page.page_id: page})),
        patch(
            "alycante.orm.access.check_access",
            side_effect=AccessError("You are not allowed to read records of model 'project.task'."),
        ),
    ):
        response = PageListColumnsView.as_view()(request, page_id=page.page_id)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_put_columns_replaces_layout_and_marks_definition_fields() -> None:
    stores = _stores()
    page_db_id = stores["core.page"].add({"page_id": "project.task.list"})
    stores["core.page.list.column"].add(
        {
            "page_id": page_db_id,
            "field_name": "priority",
            "is_hidden": False,
            "sequence": 1,
            "from_definition": True,
        }
    )
    stores["core.page.list.column"].add(
        {
            "page_id": page_db_id,
            "field_name": "legacy",
            "is_hidden": False,
            "sequence": 2,
            "from_definition": False,
        }
    )
    page = _list_page()

    response = _call_columns(
        "PUT",
        page.page_id,
        body=[
            {"field_name": "priority", "is_hidden": True, "sequence": 0},
            {"field_name": "description", "is_hidden": False, "sequence": 1},
            {"field_name": "name", "is_hidden": False, "sequence": 2},
        ],
        env=_column_env(stores),
        pages={page.page_id: page},
    )

    assert response.status_code == status.HTTP_200_OK
    by_name = {row["field_name"]: row for row in response.data}
    assert set(by_name) == {"priority", "description", "name"}
    assert by_name["priority"]["from_definition"] is True
    assert by_name["priority"]["is_hidden"] is True
    assert by_name["priority"]["sequence"] == 0
    assert by_name["name"]["from_definition"] is True
    assert by_name["description"]["from_definition"] is False
    assert by_name["description"]["sequence"] == 1
    created = next(
        row
        for row in stores["core.page.list.column"].rows.values()
        if row["field_name"] == "description"
    )
    assert created["user_id"] == 1
    assert created["group_id"] is None
    assert "legacy" not in by_name


def test_put_columns_rejects_one2many_id_and_unknown_fields() -> None:
    stores = _stores()
    page_db_id = stores["core.page"].add({"page_id": "project.task.list"})
    stores["core.page.list.column"].add(
        {
            "page_id": page_db_id,
            "field_name": "name",
            "is_hidden": False,
            "sequence": 0,
            "from_definition": True,
        }
    )
    page = _list_page()
    env = _column_env(stores)

    for field_name in ("line_ids", "id", "missing", "computed"):
        response = _call_columns(
            "PUT",
            page.page_id,
            body=[{"field_name": field_name, "is_hidden": False, "sequence": 0}],
            env=env,
            pages={page.page_id: page},
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert field_name in response.data["error"]

    remaining = list(stores["core.page.list.column"].rows.values())
    assert [row["field_name"] for row in remaining] == ["name"]


@pytest.mark.parametrize(
    "body",
    [
        {"columns": []},
        ["name"],
        [{"field_name": "", "is_hidden": False, "sequence": 0}],
        [{"field_name": "name", "is_hidden": 0, "sequence": 0}],
        [{"field_name": "name", "is_hidden": False, "sequence": "0"}],
        [
            {"field_name": "name", "is_hidden": False, "sequence": 0},
            {"field_name": "name", "is_hidden": True, "sequence": 1},
        ],
    ],
)
def test_put_columns_rejects_invalid_payloads(body: Any) -> None:
    stores = _stores()
    stores["core.page"].add({"page_id": "project.task.list"})
    page = _list_page()
    response = _call_columns(
        "PUT",
        page.page_id,
        body=body,
        env=_column_env(stores),
        pages={page.page_id: page},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_put_columns_returns_404_when_page_is_not_synced() -> None:
    page = _list_page()
    response = _call_columns(
        "PUT",
        page.page_id,
        body=[],
        env=_column_env(_stores()),
        pages={page.page_id: page},
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_declared_one2many_stays_from_definition() -> None:
    page = _list_page()
    page.fields = ["name", "line_ids"]
    stores = _stores()
    stores["core.page"].add({"page_id": page.page_id})
    response = _call_columns(
        "PUT",
        page.page_id,
        body=[
            {"field_name": "line_ids", "is_hidden": False, "sequence": 0},
            {"field_name": "name", "is_hidden": True, "sequence": 1},
        ],
        env=_column_env(stores),
        pages={page.page_id: page},
    )
    assert response.status_code == status.HTTP_200_OK
    by_name = {row["field_name"]: row for row in response.data}
    assert by_name["line_ids"]["from_definition"] is True
    assert by_name["name"]["from_definition"] is True
    assert by_name["name"]["is_hidden"] is True


def test_page_columns_route_is_registered() -> None:
    import alycante.addons.core.controllers.health  # noqa: F401
    from alycante.http.registry import route_registry

    route = route_registry.get("core.page.columns")
    assert route.path == "pages/<str:page_id>/columns/"
    assert route.methods == ("GET", "PUT")
    assert issubclass(route.view, PageListColumnsView)
