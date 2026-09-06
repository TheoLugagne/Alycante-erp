"""Tests for document.slash.command validation."""

from __future__ import annotations

import pytest

from alycante.exceptions import ValidationError
from alycante.addons.document.models.SlashCommand import SlashCommand


def test_insert_text_requires_content_for_targeted_editors() -> None:
    with pytest.raises(ValidationError, match="Insert-text slash commands require content"):
        SlashCommand._validate_vals(
            {
                "action_type": "insert_text",
                "target_content_type": "markdown",
                "content_markdown": "",
            }
        )


def test_insert_text_all_requires_all_content_fields() -> None:
    with pytest.raises(ValidationError, match="Insert-text slash commands require content"):
        SlashCommand._validate_vals(
            {
                "action_type": "insert_text",
                "target_content_type": "all",
                "content_html": "<p>Hi</p>",
                "content_markdown": "- ",
            }
        )


def test_builtin_requires_action_key() -> None:
    with pytest.raises(ValidationError, match="Built-in slash commands require an action key"):
        SlashCommand._validate_vals({"action_type": "builtin", "action_key": ""})


def test_insert_text_accepts_valid_content() -> None:
    SlashCommand._validate_vals(
        {
            "action_type": "insert_text",
            "target_content_type": "html",
            "content_html": "<p>Hi</p>",
        }
    )


def test_builtin_accepts_action_key() -> None:
    SlashCommand._validate_vals(
        {
            "action_type": "builtin",
            "action_key": "link",
        }
    )
