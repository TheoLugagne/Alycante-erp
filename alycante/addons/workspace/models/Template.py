from __future__ import annotations

from typing import Any

from alycante.addons.workspace.access import WorkspaceScopedAccess
from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields


class Template(WorkspaceScopedAccess, Model):
    _name = "workspace.template"
    _description = "Workspace Page Template"

    workspace_id = fields.Many2One(
        "workspace.workspace",
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(required=True)
    description = fields.Text()
    source_document_id = fields.Many2One(
        "document.document",
        required=True,
        ondelete="set null",
    )
    is_default = fields.Boolean(default=False)
    is_global = fields.Boolean(default=False)

    @classmethod
    def _validate_template_row(
        cls,
        env: Any,
        vals: dict[str, Any],
        *,
        exclude_id: int | None = None,
    ) -> None:
        is_global = bool(vals.get("is_global"))
        workspace_id = vals.get("workspace_id")
        source_document_id = vals.get("source_document_id")

        if is_global:
            if workspace_id is not None:
                raise ValidationError(_("Global templates cannot belong to a workspace."))
        elif workspace_id is None:
            raise ValidationError(_("Workspace is required for non-global templates."))

        if source_document_id is not None:
            document = env["document.document"].browse(int(source_document_id)).exists()
            if not document:
                raise ValidationError(_("Template source document was not found."))
            row = document.read(["is_template"])[0]
            if not row.get("is_template"):
                raise ValidationError(_("Template source documents must be marked as templates."))

    def create(self, vals: dict[str, Any]) -> Any:
        self._validate_template_row(self.env, vals)
        return super().create(vals)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if not {"is_global", "workspace_id", "source_document_id"}.intersection(vals.keys()):
            return

        rows = recordset.read(["is_global", "workspace_id", "source_document_id"])
        for row in rows:
            merged = {
                "is_global": vals.get("is_global", row.get("is_global")),
                "workspace_id": vals.get("workspace_id", row.get("workspace_id")),
                "source_document_id": vals.get(
                    "source_document_id",
                    row.get("source_document_id"),
                ),
            }
            cls._validate_template_row(
                recordset.env,
                merged,
                exclude_id=int(row["id"]),
            )
