"""Tests for project_workspace ORM bridge extensions."""

from __future__ import annotations

from alycante.modules.registry import load_addon
from alycante.orm.models import ModelRegistry


def test_project_workspace_bridge_fields() -> None:
    registry = ModelRegistry()
    loaded: set[str] = set()
    load_addon("project", registry=registry, load_http=False, _loaded=loaded)
    load_addon("workspace", registry=registry, load_http=False, _loaded=loaded)
    load_addon("project_workspace", registry=registry, load_http=False, _loaded=loaded)

    workspace_cls = registry["workspace.workspace"]
    assert "project_id" in workspace_cls._fields
    project_field = workspace_cls._fields["project_id"]
    assert project_field.model == "project.project"
    assert project_field.ondelete == "set null"

    project_cls = registry["project.project"]
    assert "workspace_ids" in project_cls._fields
    workspace_field = project_cls._fields["workspace_ids"]
    assert workspace_field.model == "workspace.workspace"
    assert workspace_field.inverse == "project_id"
