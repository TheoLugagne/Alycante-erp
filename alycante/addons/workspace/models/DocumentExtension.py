from __future__ import annotations

from typing import Any

from alycante.addons.workspace.access import document_access_domain, enforce_workspace_scope
from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields
from alycante.tools.wikilinks import sync_document_links

CONTENT_FIELDS = frozenset(
    {"content_html", "content_markdown", "content_text", "content_type"}
)


class DocumentWorkspaceExtension(Model):
    _inherit = "document.document"
    _sequence = 10

    workspace_id = fields.Many2One(
        "workspace.workspace",
        index=True,
        ondelete="cascade",
    )
    parent_id = fields.Many2One(
        "document.document",
        index=True,
        ondelete="set null",
    )
    child_ids = fields.One2Many("document.document", inverse="parent_id")
    sequence = fields.Integer(default=10)
    icon = fields.Char()
    is_template = fields.Boolean(default=False)
    property_value_ids = fields.One2Many(
        "workspace.property.value",
        inverse="document_id",
    )
    embedded_database_ids = fields.One2Many(
        "workspace.embedded.database",
        inverse="document_id",
    )
    link_source_ids = fields.One2Many("workspace.link", inverse="source_id")
    link_target_ids = fields.One2Many("workspace.link", inverse="target_id")
    favorite_ids = fields.One2Many("workspace.favorite", inverse="document_id")
    page_view_ids = fields.One2Many("workspace.page.view", inverse="document_id")

    @classmethod
    def _record_access_domain(cls, env: Any) -> list[Any]:
        return document_access_domain(env)

    @classmethod
    def _check_access(
        cls,
        recordset: Any,
        operation: str,
        vals: dict[str, Any] | None = None,
    ) -> bool:
        return enforce_workspace_scope(recordset, operation, vals)

    @classmethod
    def _validate_parent_cycle(
        cls,
        env: Any,
        document_id: int,
        parent_id: int | None,
    ) -> None:
        if parent_id is None:
            return
        if int(parent_id) == int(document_id):
            raise ValidationError(_("A document cannot be its own parent."))

        seen: set[int] = {int(document_id)}
        current_id: int | None = int(parent_id)
        Document = env["document.document"]

        while current_id is not None:
            if current_id in seen:
                raise ValidationError(_("Parent assignment would create a cycle."))
            seen.add(current_id)

            parent = Document.browse(current_id).exists()
            if not parent:
                break

            rows = parent.read(["parent_id"])
            parent_value = rows[0].get("parent_id")
            current_id = int(parent_value) if parent_value is not None else None

    @classmethod
    def _on_create(cls, recordset: Any, vals_list: list[dict[str, Any]]) -> None:
        rows = recordset.read(["id"])
        for row in rows:
            sync_document_links(recordset.env, int(row["id"]))

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if "parent_id" in vals:
            parent_id = vals.get("parent_id")
            rows = recordset.read(["id"])
            for row in rows:
                cls._validate_parent_cycle(
                    recordset.env,
                    int(row["id"]),
                    parent_id,
                )

        if CONTENT_FIELDS.intersection(vals.keys()):
            rows = recordset.read(["id"])
            for row in rows:
                sync_document_links(recordset.env, int(row["id"]))
