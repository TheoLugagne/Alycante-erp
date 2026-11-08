from __future__ import annotations

from typing import Any

from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields

_CONTENT_FIELD_BY_TARGET = {
    "html": "content_html",
    "markdown": "content_markdown",
    "text": "content_text",
}


class SlashCommand(Model):
    _name = "document.slash.command"
    _description = "Editor slash command"
    _order = "sequence, id"

    title = fields.Char(required=True)
    description = fields.Char(required=True)
    keywords = fields.Char()
    target_content_type = fields.Selection([
        ("all", "All"),
        ("html", "HTML"),
        ("markdown", "Markdown"),
        ("text", "Text"),
    ], required=True, default="all")
    action_type = fields.Selection([
        ("insert_text", "Insert text"),
        ("builtin", "Built-in"),
    ], required=True, default="insert_text")
    content_html = fields.Text()
    content_markdown = fields.Text()
    content_text = fields.Text()
    action_key = fields.Char()
    editor_scope = fields.Selection([
        ("document", "Document"),
        ("workspace", "Workspace"),
    ], required=True, default="document")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    @classmethod
    def _required_content_fields(cls, target_content_type: str) -> list[str]:
        if target_content_type == "all":
            return ["content_html", "content_markdown", "content_text"]
        field_name = _CONTENT_FIELD_BY_TARGET.get(target_content_type)
        return [field_name] if field_name else []

    @classmethod
    def _validate_vals(
        cls,
        vals: dict[str, Any],
        record_vals: dict[str, Any] | None = None,
    ) -> None:
        merged = {**(record_vals or {}), **vals}
        action_type = merged.get("action_type") or "insert_text"

        if action_type == "builtin":
            action_key = merged.get("action_key")
            if not action_key or not str(action_key).strip():
                raise ValidationError(_("Built-in slash commands require an action key."))
            return

        target_content_type = merged.get("target_content_type") or "all"
        missing = [
            field_name
            for field_name in cls._required_content_fields(target_content_type)
            if not str(merged.get(field_name) or "").strip()
        ]
        if missing:
            raise ValidationError(
                _("Insert-text slash commands require content for each targeted editor type.")
            )

    @classmethod
    def _on_create(cls, recordset: Any, vals_list: list[dict[str, Any]]) -> None:
        for vals in vals_list:
            cls._validate_vals(vals)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if not vals:
            return
        field_names = [
            name
            for name in cls._fields
            if name != "id"
        ]
        rows = recordset.read(field_names)
        for row in rows:
            cls._validate_vals(vals, row)
