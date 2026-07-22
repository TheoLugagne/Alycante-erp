"""Tests for project_workspace page extensions."""

from __future__ import annotations

from alycante.http.pages import (
    PageDefinition,
    _attach_extensions_to_pages,
    _merge_extension_metadata,
    _resolve_page_inheritance,
    _resolve_root_page_id,
)


def _form_page(page_id: str, *, fields: list | None = None) -> PageDefinition:
    return PageDefinition(
        page_id=page_id,
        addon="test",
        type="form",
        path=f"/test/{page_id}",
        model="test.model",
        fields=fields or ["name"],
    )


def test_project_form_extension_merges_workspace_ids_field() -> None:
    base = _form_page("project.project.form", fields=["name", "description"])
    extension = PageDefinition(
        page_id="project_workspace.project.form",
        addon="project_workspace",
        type="",
        path="",
        inherit="project.project.form",
        fields=["workspace_ids"],
        sequence=10,
    )

    pages_by_id = {
        "project.project.form": base,
        "project_workspace.project.form": extension,
    }
    _resolve_page_inheritance(extension, pages_by_id)
    _merge_extension_metadata(base, [extension], pages_by_id=pages_by_id)

    assert "workspace_ids" in base.fields
    assert base.fields.index("workspace_ids") == len(base.fields) - 1


def test_workspace_form_extension_merges_project_id_field() -> None:
    base = _form_page("workspace.workspace.form", fields=["name", "description"])
    extension = PageDefinition(
        page_id="project_workspace.workspace.form",
        addon="project_workspace",
        type="",
        path="",
        inherit="workspace.workspace.form",
        fields=["project_id"],
        sequence=10,
    )

    pages_by_id = {
        "workspace.workspace.form": base,
        "project_workspace.workspace.form": extension,
    }
    _resolve_page_inheritance(extension, pages_by_id)
    _merge_extension_metadata(base, [extension], pages_by_id=pages_by_id)

    assert "project_id" in base.fields


def test_embedded_database_config_extension_attaches_to_workspace_modal() -> None:
    base = PageDefinition(
        page_id="workspace.embedded-database.config",
        addon="workspace",
        type="list",
        path="/workspace/_embedded-database-config",
    )
    extension = PageDefinition(
        page_id="project_workspace.embedded-database.config",
        addon="project_workspace",
        type="",
        path="",
        inherit="workspace.embedded-database.config",
        sequence=10,
    )

    pages_by_id = {
        "workspace.embedded-database.config": base,
        "project_workspace.embedded-database.config": extension,
    }

    assert _resolve_root_page_id(
        "project_workspace.embedded-database.config",
        pages_by_id,
    ) == "workspace.embedded-database.config"

    _attach_extensions_to_pages({"workspace.embedded-database.config": base}, [extension], pages_by_id)
    assert [item.page_id for item in base.extensions] == [
        "project_workspace.embedded-database.config",
    ]
