"""Tests for project.task tag_ids filtered by project."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from alycante.exceptions import ValidationError
from alycante.http.tsx_pages import extract_page_definition


def test_validate_tags_project_rejects_tag_from_another_project() -> None:
    from alycante.addons.project.models.Task import Task

    env = MagicMock()
    tags = MagicMock()
    tags.exists.return_value = tags
    tags.ids = (2,)
    tags.read.return_value = [{"id": 2, "project_ids": [9]}]
    env.__getitem__.return_value.browse.return_value = tags

    with pytest.raises(ValidationError, match="must belong to the same project"):
        Task._validate_tags_project(env, 5, [2])


def test_validate_tags_project_accepts_tag_linked_to_project() -> None:
    from alycante.addons.project.models.Task import Task

    env = MagicMock()
    tags = MagicMock()
    tags.exists.return_value = tags
    tags.ids = (2,)
    tags.read.return_value = [{"id": 2, "project_ids": [5, 9]}]
    env.__getitem__.return_value.browse.return_value = tags

    Task._validate_tags_project(env, 5, [2])


def test_validate_tags_project_skips_empty_tags() -> None:
    from alycante.addons.project.models.Task import Task

    Task._validate_tags_project(MagicMock(), None, [])
    Task._validate_tags_project(MagicMock(), 5, None)


def test_validate_tags_project_requires_project_when_tags_set() -> None:
    from alycante.addons.project.models.Task import Task

    with pytest.raises(ValidationError, match="Task tags require a project"):
        Task._validate_tags_project(MagicMock(), None, [2])


def test_m2m_ids_ignores_command_tuples() -> None:
    from alycante.addons.project.models.Task import Task

    assert Task._m2m_ids([3, 7]) == [3, 7]
    assert Task._m2m_ids([]) == []
    assert Task._m2m_ids(None) == []
    assert Task._m2m_ids([(7, 0, [3])]) == []


def test_task_form_filters_tags_by_project_domain() -> None:
    source = Path("alycante/addons/project/views/TaskForm.tsx").read_text(
        encoding="utf-8"
    )
    raw = extract_page_definition(source, context="TaskForm")
    assert raw is not None
    tag_spec = next(
        item
        for item in raw["fields"]
        if isinstance(item, dict) and item.get("name") == "tag_ids"
    )
    assert tag_spec["domain"] == [["project_ids", "=", {"ref": "project_id"}]]
