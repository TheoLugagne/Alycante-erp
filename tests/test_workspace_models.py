"""Tests for workspace ORM extensions and validations."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from alycante.exceptions import ValidationError
from alycante.addons.workspace.models.DocumentExtension import DocumentWorkspaceExtension


def test_validate_parent_cycle_rejects_self_parent() -> None:
    with pytest.raises(ValidationError, match="own parent"):
        DocumentWorkspaceExtension._validate_parent_cycle(MagicMock(), 5, 5)


def test_validate_parent_cycle_rejects_cycle() -> None:
    parent = MagicMock()
    parent.exists.return_value = parent
    parent.read.side_effect = [
        [{"parent_id": 7}],
        [{"parent_id": 5}],
    ]

    env = MagicMock()
    env.__getitem__.return_value.browse.return_value = parent

    with pytest.raises(ValidationError, match="cycle"):
        DocumentWorkspaceExtension._validate_parent_cycle(env, 5, 7)


def test_validate_parent_cycle_allows_valid_chain() -> None:
    parent = MagicMock()
    parent.exists.return_value = parent
    parent.read.return_value = [{"parent_id": None}]

    env = MagicMock()
    env.__getitem__.return_value.browse.return_value = parent

    DocumentWorkspaceExtension._validate_parent_cycle(env, 5, 7)

