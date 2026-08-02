"""Tests for workspace template and document template flags."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from alycante.exceptions import ValidationError
from alycante.addons.workspace.models.Template import Template


def test_template_requires_workspace_when_not_global() -> None:
    with pytest.raises(ValidationError, match="Workspace is required"):
        Template._validate_template_row(MagicMock(), {"is_global": False, "workspace_id": None})


def test_template_rejects_workspace_on_global_template() -> None:
    with pytest.raises(ValidationError, match="cannot belong to a workspace"):
        Template._validate_template_row(
            MagicMock(),
            {"is_global": True, "workspace_id": 3},
        )


def test_template_requires_template_source_document_flag() -> None:
    document = MagicMock()
    document.exists.return_value = document
    document.read.return_value = [{"is_template": False}]

    env = MagicMock()
    env.__getitem__.return_value.browse.return_value = document

    with pytest.raises(ValidationError, match="marked as templates"):
        Template._validate_template_row(
            env,
            {"is_global": True, "workspace_id": None, "source_document_id": 8},
        )
