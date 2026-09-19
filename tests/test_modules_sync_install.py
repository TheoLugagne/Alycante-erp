"""Integration tests for writing-module sync, discovery, and install ordering."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from alycante.exceptions import AlycanteError
from alycante.http.pages import load_view_registries, page_registry
from alycante.modules.installation import install_module, sync_available_modules
from alycante.modules.registry import (
    _list_available_addons,
    _read_manifest,
    discover_addons,
    load_addon,
)
from alycante.orm.models import ModelRegistry


WRITING_MODULES = ("project", "workspace", "project_workspace")


def test_writing_modules_are_discoverable() -> None:
    available = set(_list_available_addons())
    for slug in WRITING_MODULES:
        assert slug in available


def test_writing_modules_manifest_dependencies() -> None:
    project = _read_manifest("project")
    workspace = _read_manifest("workspace")
    bridge = _read_manifest("project_workspace")

    assert project["depends"] == ["core"]
    assert workspace["depends"] == ["core", "document"]
    assert bridge["depends"] == ["project", "workspace"]


def test_workspace_manifest_declares_seed_data() -> None:
    workspace = _read_manifest("workspace")

    assert "data/templates.yaml" in workspace["data"]
    assert "data/slash_commands.yaml" in workspace["data"]
    assert "data/permissions.yaml" in workspace["data"]


def test_discover_addons_resolves_writing_module_order() -> None:
    ordered = discover_addons(list(WRITING_MODULES))

    assert ordered.index("core") < ordered.index("document")
    assert ordered.index("document") < ordered.index("workspace")
    assert ordered.index("core") < ordered.index("project")
    assert ordered.index("project") < ordered.index("project_workspace")
    assert ordered.index("workspace") < ordered.index("project_workspace")


def test_load_writing_addons_registers_expected_models() -> None:
    registry = ModelRegistry()
    loaded: set[str] = set()
    for slug in discover_addons(list(WRITING_MODULES)):
        load_addon(slug, registry=registry, load_http=False, _loaded=loaded)

    expected_models = {
        "project.project",
        "project.task",
        "project.tag",
        "project.milestone",
        "workspace.workspace",
        "workspace.link",
        "workspace.property.definition",
        "workspace.property.value",
        "workspace.template",
        "workspace.favorite",
        "workspace.page.view",
        "workspace.embedded.database",
    }
    for model_name in expected_models:
        assert model_name in registry

    workspace_cls = registry["workspace.workspace"]
    project_cls = registry["project.project"]
    tag_cls = registry["project.tag"]
    task_cls = registry["project.task"]
    assert "project_id" in workspace_cls._fields
    assert "workspace_ids" in project_cls._fields
    assert "project_ids" in tag_cls._fields
    assert "tag_ids" in task_cls._fields
    assert project_cls._fields["tag_ids"].relation == tag_cls._fields["project_ids"].relation
    assert project_cls._fields["tag_ids"].relation == "project_project_tag_ids_rel"


def test_sync_available_modules_upserts_writing_modules() -> None:
    stored: dict[str, dict[str, object]] = {}
    next_id = 1

    class ModuleMock:
        def search(self, domain: list, limit: int | None = None) -> MagicMock:
            slug = next(value for field, _op, value in domain if field == "slug")
            recordset = MagicMock()
            if slug in stored:
                recordset.__bool__.return_value = True
                recordset.id = stored[slug]["id"]

                def _write(vals: dict[str, object], *, slug_key: str = slug) -> None:
                    stored[slug_key].update(vals)

                recordset.write.side_effect = _write
            else:
                recordset.__bool__.return_value = False
            return recordset

        def create(self, vals: dict[str, object]) -> MagicMock:
            nonlocal next_id
            slug = str(vals["slug"])
            stored[slug] = {"id": next_id, **vals}
            next_id += 1
            created = MagicMock()
            created.id = stored[slug]["id"]
            return created

    env = MagicMock()
    env.__getitem__.return_value = ModuleMock()

    sync_available_modules(env)

    for slug in WRITING_MODULES:
        manifest = _read_manifest(slug)
        assert slug in stored
        assert stored[slug]["name"] == manifest["name"]
        assert stored[slug]["version"] == manifest["version"]


def test_load_manifest_data_syncs_models_before_seed_files() -> None:
    from alycante.modules.installation import _load_manifest_data

    env = MagicMock()
    manifest = {"data": ["data/status.yaml"]}

    with (
        patch("alycante.modules.metadata_sync.sync_models_and_fields") as sync_models,
        patch("alycante.modules.data_loader.load_manifest_data_file") as load_data,
    ):
        _load_manifest_data(env, "project", manifest)

    sync_models.assert_called_once_with(env, ["project"])
    load_data.assert_called_once_with(env, "project", "data/status.yaml", upgrade=False)


def test_install_project_workspace_requires_project_dependency() -> None:
    env = MagicMock()
    installed = ["core", "document", "workspace"]

    with (
        patch("alycante.modules.installation.get_installed_addon_names", return_value=installed),
        pytest.raises(AlycanteError, match="project"),
    ):
        install_module(env, "project_workspace")


def test_load_view_registries_registers_writing_module_pages() -> None:
    page_registry.clear()
    addon_names = discover_addons(["core", "document", *WRITING_MODULES])
    load_view_registries(addon_names)

    task_list = page_registry.get("project.task.list")
    assert task_list is not None
    assert task_list.kanban is not None
    assert task_list.kanban["groupBy"] == "status_id"

    workspace_browser = page_registry.get("workspace.browser")
    assert workspace_browser is not None
    assert workspace_browser.path == "/workspace/workspaces/:id/browse"

    workspace_graph = page_registry.get("workspace.graph")
    assert workspace_graph is not None
    assert workspace_graph.path == "/workspace/workspaces/:id/graph"

    template_list = page_registry.get("workspace.template.list")
    assert template_list is not None
    assert template_list.api_route == "/api/workspace/templates/"

    property_list = page_registry.get("workspace.property.definition.list")
    assert property_list is not None
    assert property_list.api_route == "/api/workspace/property.definitions/"

    project_form = page_registry.get("project.project.form")
    assert "workspace_ids" in project_form.fields

    workspace_form = page_registry.get("workspace.workspace.form")
    assert "project_id" in workspace_form.fields
