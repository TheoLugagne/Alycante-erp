"""Tests for project.task subtasks, completion, and blocking tasks."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.exceptions import ValidationError
from alycante.http.tsx_pages import extract_page_definition
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset


def test_completion_percent_counts_done_children_only() -> None:
    from alycante.addons.project.models.Task import Task

    assert Task._completion_percent(0, 0) == 0
    assert Task._completion_percent(1, 2) == 50
    assert Task._completion_percent(2, 3) == 66
    assert Task._completion_percent(3, 3) == 100


def test_done_status_requires_every_subtask_done() -> None:
    from alycante.addons.project.models.Task import Task

    with pytest.raises(ValidationError, match="subtask is not Done"):
        Task._validate_status_transition(
            new_is_done=True,
            child_done_flags=[True, False],
            blocker_done_flags=[],
        )

    Task._validate_status_transition(
        new_is_done=True,
        child_done_flags=[True, True],
        blocker_done_flags=[],
    )
    Task._validate_status_transition(
        new_is_done=True,
        child_done_flags=[],
        blocker_done_flags=[],
    )


def test_in_progress_to_done_rejects_open_blocking_tasks() -> None:
    from alycante.addons.project.models.Task import Task

    with pytest.raises(ValidationError, match="blocking task is not Done"):
        Task._validate_status_transition(
            new_is_done=True,
            child_done_flags=[],
            blocker_done_flags=[True, False],
        )


def test_finished_blocker_allows_in_progress_to_done() -> None:
    from alycante.addons.project.models.Task import Task

    Task._validate_status_transition(
        new_is_done=True,
        child_done_flags=[],
        blocker_done_flags=[True],
    )


def test_open_blocker_blocks_done_from_any_previous_status() -> None:
    from alycante.addons.project.models.Task import Task

    with pytest.raises(ValidationError, match="blocking task is not Done"):
        Task._validate_status_transition(
            new_is_done=True,
            child_done_flags=[],
            blocker_done_flags=[False],
        )


def test_auto_done_when_completion_reaches_100() -> None:
    from alycante.addons.project.models.Task import Task

    assert Task._should_auto_done(
        percent=100,
        current_is_done=False,
        current_is_cancelled=False,
        blocker_done_flags=[True],
    )
    assert not Task._should_auto_done(
        percent=100,
        current_is_done=False,
        current_is_cancelled=False,
        blocker_done_flags=[False],
    )


def test_auto_done_skips_open_blocker_cancelled_and_partial_completion() -> None:
    from alycante.addons.project.models.Task import Task

    assert not Task._should_auto_done(
        percent=100,
        current_is_done=False,
        current_is_cancelled=False,
        blocker_done_flags=[False],
    )
    assert not Task._should_auto_done(
        percent=100,
        current_is_done=False,
        current_is_cancelled=True,
        blocker_done_flags=[],
    )
    assert not Task._should_auto_done(
        percent=50,
        current_is_done=False,
        current_is_cancelled=False,
        blocker_done_flags=[],
    )


def _task_rows() -> dict[int, dict[str, Any]]:
    return {
        1: {"project_id": 5, "parent_id": None, "status_id": 20, "child_ids": [], "blocking_task_ids": []},
        2: {"project_id": 5, "parent_id": 1, "status_id": 30, "child_ids": [], "blocking_task_ids": []},
        3: {"project_id": 9, "parent_id": None, "status_id": 20, "child_ids": [], "blocking_task_ids": []},
        4: {"project_id": 5, "parent_id": 2, "status_id": 10, "child_ids": [], "blocking_task_ids": []},
        6: {"project_id": 5, "parent_id": None, "status_id": 10, "child_ids": [], "blocking_task_ids": []},
    }


def _scripted_env(
    rows: dict[int, dict[str, Any]],
) -> tuple[MagicMock, list[tuple[Any, dict[str, Any]]], list[tuple[str, Any]]]:
    writes: list[tuple[Any, dict[str, Any]]] = []
    executed: list[tuple[str, Any]] = []

    def browse(ids: int | list[int] | tuple[int, ...]) -> MagicMock:
        id_list = [int(ids)] if isinstance(ids, int) else [int(item) for item in ids]
        existing = [task_id for task_id in id_list if task_id in rows]
        recordset = MagicMock()
        recordset.ids = tuple(existing)
        recordset.__bool__.return_value = bool(existing)
        recordset.exists.return_value = recordset

        def read(field_names: list[str]) -> list[dict[str, Any]]:
            loaded = []
            for task_id in existing:
                row = {"id": task_id}
                for field_name in field_names:
                    if field_name == "id":
                        continue
                    row[field_name] = rows[task_id].get(field_name)
                loaded.append(row)
            return loaded

        recordset.read.side_effect = read

        def write(vals: dict[str, Any]) -> bool:
            writes.append((id_list, vals))
            return True

        recordset.write.side_effect = write
        return recordset

    task_model = MagicMock()
    task_model.browse.side_effect = browse

    def status_search(domain: list[Any], limit: int | None = None) -> MagicMock:
        yaml_ref = domain[0][2]
        mapping = {
            "project.status_task_done": 30,
            "project.status_task_in_progress": 20,
            "project.status_task_cancelled": 40,
        }
        found = MagicMock()
        if yaml_ref not in mapping:
            found.__bool__.return_value = False
            return found
        found.__bool__.return_value = True
        found.id = mapping[yaml_ref]
        return found

    status_model = MagicMock()
    status_model.search.side_effect = status_search

    status_rows = {
        10: {
            "yaml_ref": "project.status_task_todo",
            "name": "To Do",
            "target_slug": "project.task",
            "target": "Task",
        },
        20: {
            "yaml_ref": "project.status_task_in_progress",
            "name": "In Progress",
            "target_slug": "project.task",
            "target": "Task",
        },
        30: {
            "yaml_ref": "project.status_task_done",
            "name": "Done",
            "target_slug": "project.task",
            "target": "Task",
        },
        40: {
            "yaml_ref": "project.status_task_cancelled",
            "name": "Cancelled",
            "target_slug": "project.task",
            "target": "Task",
        },
    }

    def status_browse(ids: int | list[int] | tuple[int, ...]) -> MagicMock:
        id_list = [int(ids)] if isinstance(ids, int) else [int(item) for item in ids]
        loaded = []
        for status_id in id_list:
            row = status_rows.get(status_id)
            if row is None:
                continue
            loaded.append({"id": status_id, **row})
        recordset = MagicMock()
        recordset.exists.return_value = recordset
        recordset.__bool__.return_value = bool(loaded)
        recordset.read.return_value = loaded
        return recordset

    status_model.browse.side_effect = status_browse

    env = MagicMock()
    env.context = {}
    env.__getitem__.side_effect = lambda name: status_model if name == "project.status" else task_model
    cursor = MagicMock()
    cursor.execute.side_effect = lambda query, params=None: executed.append((query, params))
    env.cr.cursor.return_value.__enter__.return_value = cursor
    return env, writes, executed


def test_parent_must_share_project_and_cannot_cycle() -> None:
    from alycante.addons.project.models.Task import Task

    env, _writes, _executed = _scripted_env(_task_rows())

    with pytest.raises(ValidationError, match="same project"):
        Task._validate_parent(env, 1, 5, 3)

    with pytest.raises(ValidationError, match="its own parent"):
        Task._validate_parent(env, 1, 5, 1)

    with pytest.raises(ValidationError, match="descendant of itself"):
        Task._validate_parent(env, 1, 5, 4)

    Task._validate_parent(env, 1, 5, 6)


def test_blocking_task_cannot_be_self_or_another_project() -> None:
    from alycante.addons.project.models.Task import Task

    env, _writes, _executed = _scripted_env(_task_rows())

    with pytest.raises(ValidationError, match="cannot block itself"):
        Task._validate_blocking(env, 1, 5, [1])

    with pytest.raises(ValidationError, match="same project"):
        Task._validate_blocking(env, 1, 5, [3])

    Task._validate_blocking(env, 1, 5, [2])


def test_refresh_sets_parent_done_at_full_completion() -> None:
    from alycante.addons.project.models.Task import Task

    rows = _task_rows()
    rows[1]["child_ids"] = [2]
    rows[1]["status_id"] = 20
    rows[2]["status_id"] = 30
    env, writes, executed = _scripted_env(rows)

    Task._refresh_parents(env, {1})

    assert executed
    assert executed[0][1] == [100, 1]
    assert writes == [([1], {"status_id": 30})]


def test_refresh_keeps_status_when_blocking_task_is_open() -> None:
    from alycante.addons.project.models.Task import Task

    rows = _task_rows()
    rows[1]["child_ids"] = [2]
    rows[1]["status_id"] = 20
    rows[1]["blocking_task_ids"] = [4]
    rows[2]["status_id"] = 30
    rows[4]["status_id"] = 10
    env, writes, executed = _scripted_env(rows)

    Task._refresh_parents(env, {1})

    assert executed[0][1] == [100, 1]
    assert writes == []


def test_check_write_rejects_done_before_using_open_subtasks() -> None:
    from alycante.addons.project.models.Task import Task

    rows = _task_rows()
    rows[2]["status_id"] = 10
    env, _writes, _executed = _scripted_env(rows)
    recordset = MagicMock()
    recordset.env = env
    recordset.read.return_value = [
        {
            "id": 1,
            "project_id": 5,
            "parent_id": None,
            "status_id": 10,
            "child_ids": [2],
            "blocking_task_ids": [],
        }
    ]

    with pytest.raises(ValidationError, match="subtask is not Done"):
        Task._check_write(recordset, {"status_id": 30})


def test_check_write_rejects_done_when_a_blocking_task_is_open() -> None:
    from alycante.addons.project.models.Task import Task

    rows = _task_rows()
    rows[1]["status_id"] = 10
    rows[1]["blocking_task_ids"] = [4]
    rows[4]["status_id"] = 10
    env, _writes, _executed = _scripted_env(rows)
    recordset = MagicMock()
    recordset.env = env
    recordset.read.return_value = [
        {
            "id": 1,
            "project_id": 5,
            "parent_id": None,
            "status_id": 10,
            "child_ids": [],
            "blocking_task_ids": [4],
        }
    ]

    with pytest.raises(ValidationError, match="blocking task is not Done"):
        Task._check_write(recordset, {"status_id": 30})


def test_create_validates_before_insert(monkeypatch: pytest.MonkeyPatch) -> None:
    from alycante.addons.project.models.Status import Status
    from alycante.addons.project.models.Task import Task

    def reject(cls: type, env: Any, vals: dict[str, Any]) -> None:
        raise ValidationError("blocked")

    monkeypatch.setattr(Task, "_validate_new_task", classmethod(reject))
    monkeypatch.setattr(Status, "apply_default", lambda *args, **kwargs: None)
    monkeypatch.setattr(Status, "validate_for_model", lambda *args, **kwargs: None)

    with pytest.raises(ValidationError, match="blocked"):
        Recordset(MagicMock(), Task).create({"name": "Task", "project_id": 5})


def test_blocking_relation_uses_explicit_table() -> None:
    from alycante.addons.project.models.Task import Task

    field = Task._fields["blocking_task_ids"]
    assert field.relation == "project_task_blocking_rel"
    assert field.column1 == "task_id"
    assert field.column2 == "blocking_task_id"
    assert Task._fields["completion_percent"].readonly is True
    assert Task._fields["child_ids"].inverse == "parent_id"


def test_task_form_exposes_subtasks_and_blocking_tasks() -> None:
    source = Path("alycante/addons/project/views/TaskForm.tsx").read_text(encoding="utf-8")
    raw = extract_page_definition(source, context="TaskForm")
    assert raw is not None
    names = [
        item["name"] if isinstance(item, dict) else item
        for item in raw["fields"]
    ]
    assert "parent_id" in names
    assert "completion_percent" in names
    assert "blocking_task_ids" in names
    assert "child_ids" in names
    blocking = next(
        item
        for item in raw["fields"]
        if isinstance(item, dict) and item.get("name") == "blocking_task_ids"
    )
    assert blocking["domain"] == [["project_id", "=", {"ref": "project_id"}]]
    subtasks = next(
        item
        for item in raw["fields"]
        if isinstance(item, dict) and item.get("name") == "child_ids"
    )
    assert subtasks["tab"] == "project.task.form.tab.subtasks"


def test_write_calls_check_write_before_update() -> None:
    reg = ModelRegistry()
    calls: list[str] = []

    class Item(Model):
        _name = "test.check.write"
        _registry = reg

        name = fields.Char()

        @classmethod
        def _check_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
            calls.append("check")

    reg.resolve_inheritance()

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            calls.append("sql")

        def fetchone(self) -> dict[str, int]:
            return {"id": 1}

        def fetchall(self) -> list[dict[str, Any]]:
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    env.cache = {}
    env.context = {}
    env.su = False

    Recordset(env, Item, (1,)).write({"name": "Updated"})

    assert calls.index("check") < calls.index("sql")


def test_write_skips_update_when_check_write_fails() -> None:
    reg = ModelRegistry()
    calls: list[str] = []

    class Item(Model):
        _name = "test.check.write.fail"
        _registry = reg

        name = fields.Char()

        @classmethod
        def _check_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
            calls.append("check")
            raise ValidationError("blocked")

    reg.resolve_inheritance()

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            calls.append("sql")

        def fetchone(self) -> dict[str, int]:
            return {"id": 1}

        def fetchall(self) -> list[dict[str, Any]]:
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    env.cache = {}
    env.context = {}
    env.su = False

    with pytest.raises(ValidationError, match="blocked"):
        Recordset(env, Item, (1,)).write({"name": "Updated"})

    assert calls == ["check"]
