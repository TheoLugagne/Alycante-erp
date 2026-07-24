"""Tests for project.status target model validation."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from alycante.exceptions import ValidationError
from alycante.orm.models import ModelRegistry


def test_validate_for_model_rejects_wrong_target() -> None:
    from alycante.addons.project.models.Status import Status as ProjectStatus

    reg = ModelRegistry()

    class Status(ProjectStatus):
        _name = "project.status"
        _registry = reg
        _table = "project_status"

    reg.resolve_inheritance()

    env = MagicMock()
    env.registry = reg

    status_rs = MagicMock()
    status_rs.exists.return_value = status_rs
    status_rs.read.return_value = [{"target_slug": "task", "target": "Task"}]

    env.__getitem__.return_value.browse.return_value = status_rs

    with pytest.raises(ValidationError, match="must apply to 'project.project'"):
        Status.validate_for_model(env, "project.project", 5)
