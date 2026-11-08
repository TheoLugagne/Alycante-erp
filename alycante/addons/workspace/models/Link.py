from __future__ import annotations

from typing import Any

from alycante.addons.workspace.access import WorkspaceScopedAccess
from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields


class Link(WorkspaceScopedAccess, Model):
    _name = "workspace.link"
    _description = "Document Link"

    source_id = fields.Many2One(
        "document.document",
        required=True,
        ondelete="cascade",
        index=True,
    )
    target_id = fields.Many2One(
        "document.document",
        required=True,
        ondelete="cascade",
        index=True,
    )
    link_type = fields.Selection(
        [
            ("wikilink", "Wikilink"),
            ("explicit", "Explicit"),
        ],
        required=True,
        default="wikilink",
    )

    @classmethod
    def _validate_unique_pair(
        cls,
        env: Any,
        source_id: int | None,
        target_id: int | None,
        exclude_id: int | None = None,
    ) -> None:
        if source_id is None or target_id is None:
            return
        if int(source_id) == int(target_id):
            raise ValidationError(_("A document cannot link to itself."))

        domain: list[Any] = [
            ("source_id", "=", int(source_id)),
            ("target_id", "=", int(target_id)),
        ]
        existing = env[cls._name].search(domain, limit=1)
        if existing and (exclude_id is None or existing.id != int(exclude_id)):
            raise ValidationError(_("This link already exists."))

    def create(self, vals: dict[str, Any]) -> Any:
        self._validate_unique_pair(
            self.env,
            vals.get("source_id"),
            vals.get("target_id"),
        )
        return super().create(vals)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if "source_id" not in vals and "target_id" not in vals:
            return

        rows = recordset.read(["source_id", "target_id"])
        for row in rows:
            source_id = vals.get("source_id", row.get("source_id"))
            target_id = vals.get("target_id", row.get("target_id"))
            cls._validate_unique_pair(
                recordset.env,
                source_id,
                target_id,
                exclude_id=row.get("id"),
            )
