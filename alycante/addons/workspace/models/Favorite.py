from __future__ import annotations

from typing import Any

from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields


class Favorite(Model):
    _name = "workspace.favorite"
    _description = "Workspace Favorite"

    user_id = fields.Many2One(
        "core.users",
        required=True,
        ondelete="cascade",
        index=True,
    )
    document_id = fields.Many2One(
        "document.document",
        required=True,
        ondelete="cascade",
        index=True,
    )

    @classmethod
    def _validate_unique_pair(
        cls,
        env: Any,
        user_id: int | None,
        document_id: int | None,
        exclude_id: int | None = None,
    ) -> None:
        if user_id is None or document_id is None:
            return

        existing = env[cls._name].search(
            [
                ("user_id", "=", int(user_id)),
                ("document_id", "=", int(document_id)),
            ],
            limit=1,
        )
        if existing and (exclude_id is None or existing.id != int(exclude_id)):
            raise ValidationError(_("This page is already in favorites."))

    def create(self, vals: dict[str, Any]) -> Any:
        self._validate_unique_pair(
            self.env,
            vals.get("user_id"),
            vals.get("document_id"),
        )
        return super().create(vals)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if "user_id" not in vals and "document_id" not in vals:
            return

        rows = recordset.read(["user_id", "document_id"])
        for row in rows:
            user_id = vals.get("user_id", row.get("user_id"))
            document_id = vals.get("document_id", row.get("document_id"))
            cls._validate_unique_pair(
                recordset.env,
                user_id,
                document_id,
                exclude_id=row.get("id"),
            )
