"""Tests for manifest YAML seed data loading."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from alycante.exceptions import AlycanteError
from alycante.modules.data_loader import load_manifest_data_file


def _empty_search_result() -> MagicMock:
    result = MagicMock()
    result.__bool__.return_value = False
    return result


def _found_search_result(record_id: int) -> MagicMock:
    result = MagicMock()
    result.__bool__.return_value = True
    result.id = record_id
    return result


def _make_env(*models: tuple[str, MagicMock]) -> MagicMock:
    registry = dict(models)
    env = MagicMock()
    env.registry = registry
    env.__getitem__.side_effect = lambda name: registry[name]
    env.sudo.return_value = env
    return env


def test_load_manifest_data_file_resolves_record_refs(tmp_path, monkeypatch) -> None:
    addon_root = tmp_path / "workspace"
    addon_root.mkdir()
    data_path = addon_root / "data" / "templates.yaml"
    data_path.parent.mkdir()
    data_path.write_text(
        """
- model: document.document
  records:
    - id: workspace_blank_page_document
      name: Blank page
      content_type: markdown
      content_markdown: ""
      is_template: true
- model: workspace.template
  records:
    - name: Blank page
      source_document_id:
        ref: workspace_blank_page_document
        """.strip(),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "alycante.modules.data_loader.get_addon_root",
        lambda slug: addon_root if slug == "workspace" else addon_root,
    )

    document = MagicMock()
    template = MagicMock()
    document.search.return_value = _empty_search_result()
    template.search.return_value = _empty_search_result()
    created_document = MagicMock()
    created_document.id = 12
    document.create.return_value = created_document
    created_template = MagicMock()
    created_template.id = 34
    template.create.return_value = created_template

    env = _make_env(
        ("document.document", document),
        ("workspace.template", template),
    )

    load_manifest_data_file(env, "workspace", "data/templates.yaml")

    document.create.assert_called_once_with(
        {
            "name": "Blank page",
            "content_type": "markdown",
            "content_markdown": "",
            "is_template": True,
            "yaml_ref": "document.document_workspace_blank_page_document",
        }
    )
    document.search.assert_called_once_with(
        [("yaml_ref", "=", "document.document_workspace_blank_page_document")],
        limit=1,
    )
    template.create.assert_called_once_with(
        {
            "name": "Blank page",
            "source_document_id": 12,
        }
    )


def test_load_manifest_data_file_rejects_unknown_ref(tmp_path, monkeypatch) -> None:
    addon_root = tmp_path / "workspace"
    data_path = addon_root / "data" / "broken.yaml"
    data_path.parent.mkdir(parents=True)
    data_path.write_text(
        """
- model: workspace.template
  records:
    - name: Broken
      source_document_id:
        ref: missing_document
        """.strip(),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "alycante.modules.data_loader.get_addon_root",
        lambda slug: addon_root,
    )

    template = MagicMock()
    template.search.return_value = _empty_search_result()
    env = _make_env(("workspace.template", template))

    with pytest.raises(AlycanteError, match="Unknown seed data ref"):
        load_manifest_data_file(env, "workspace", "data/broken.yaml")


def test_load_manifest_data_file_rejects_duplicate_yaml_ref(
    tmp_path, monkeypatch
) -> None:
    addon_root = tmp_path / "workspace"
    data_path = addon_root / "data" / "duplicate.yaml"
    data_path.parent.mkdir(parents=True)
    data_path.write_text(
        """
- model: document.document
  records:
    - id: duplicate_document
      name: First
      content_type: markdown
        """.strip(),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "alycante.modules.data_loader.get_addon_root",
        lambda slug: addon_root,
    )

    document = MagicMock()
    document.search.return_value = _found_search_result(7)
    env = _make_env(("document.document", document))

    with pytest.raises(AlycanteError, match="yaml_ref .* already exists"):
        load_manifest_data_file(env, "workspace", "data/duplicate.yaml")

    document.create.assert_not_called()


def test_load_manifest_data_file_resolves_full_yaml_ref_from_db(
    tmp_path, monkeypatch
) -> None:
    addon_root = tmp_path / "workspace"
    data_path = addon_root / "data" / "cross_file.yaml"
    data_path.parent.mkdir(parents=True)
    data_path.write_text(
        """
- model: workspace.template
  records:
    - name: Blank page
      source_document_id:
        ref: document.document_workspace_blank_page_document
        """.strip(),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "alycante.modules.data_loader.get_addon_root",
        lambda slug: addon_root,
    )

    document = MagicMock()
    template = MagicMock()

    def document_search(domain, limit=None):
        if domain == [
            ("yaml_ref", "=", "document.document_workspace_blank_page_document")
        ]:
            return _found_search_result(99)
        return _empty_search_result()

    document.search.side_effect = document_search
    template.search.return_value = _empty_search_result()
    created_template = MagicMock()
    created_template.id = 55
    template.create.return_value = created_template

    env = _make_env(
        ("document.document", document),
        ("workspace.template", template),
    )

    load_manifest_data_file(env, "workspace", "data/cross_file.yaml")

    template.create.assert_called_once_with(
        {
            "name": "Blank page",
            "source_document_id": 99,
        }
    )


def test_load_manifest_data_file_uses_explicit_yaml_ref(tmp_path, monkeypatch) -> None:
    addon_root = tmp_path / "workspace"
    data_path = addon_root / "data" / "explicit.yaml"
    data_path.parent.mkdir(parents=True)
    data_path.write_text(
        """
- model: document.document
  records:
    - id: ignored_short_id
      yaml_ref: custom.document.key
      name: Custom
      content_type: markdown
        """.strip(),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "alycante.modules.data_loader.get_addon_root",
        lambda slug: addon_root,
    )

    document = MagicMock()
    document.search.return_value = _empty_search_result()
    created = MagicMock()
    created.id = 3
    document.create.return_value = created
    env = _make_env(("document.document", document))

    load_manifest_data_file(env, "workspace", "data/explicit.yaml")

    document.create.assert_called_once_with(
        {
            "name": "Custom",
            "content_type": "markdown",
            "yaml_ref": "custom.document.key",
        }
    )
    document.search.assert_called_once_with(
        [("yaml_ref", "=", "custom.document.key")],
        limit=1,
    )


def test_load_manifest_data_file_upgrade_noupdate_creates_missing(
    tmp_path, monkeypatch
) -> None:
    addon_root = tmp_path / "core"
    addon_root.mkdir()
    data_path = addon_root / "data" / "permissions.yaml"
    data_path.parent.mkdir()
    data_path.write_text(
        """
- model: core.model.access
  noupdate: true
  records:
    - id: existing_row
      yaml_ref: core.model.access_existing
      name: existing
      model_name: demo.contact
      group_name: Internal
    - id: new_row
      yaml_ref: core.model.access_new
      name: new
      model_name: demo.contact
      group_name: Internal
        """.strip(),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "alycante.modules.data_loader.get_addon_root",
        lambda slug: addon_root,
    )

    access = MagicMock()
    existing = _found_search_result(5)

    def search(domain, limit=1):
        yaml_ref = domain[0][2]
        if yaml_ref == "core.model.access_existing":
            return existing
        return _empty_search_result()

    access.search.side_effect = search
    created = MagicMock()
    created.id = 9
    access.create.return_value = created
    env = _make_env(("core.model.access", access))

    load_manifest_data_file(env, "core", "data/permissions.yaml", upgrade=True)

    access.create.assert_called_once()
    created_vals = access.create.call_args[0][0]
    assert created_vals["yaml_ref"] == "core.model.access_new"
    assert created_vals["name"] == "new"
