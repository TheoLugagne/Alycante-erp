from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields
from alycante.orm.filestore import stored_filestore_location


def _create_values(
    vals: dict[str, Any] | Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    if isinstance(vals, dict):
        return [vals]
    return [item for item in vals if isinstance(item, dict)]


class DocumentPdfExtension(Model):
    _inherit = "document.document"

    content_type = fields.Selection(
        [
            ("html", "HTML"),
            ("markdown", "Markdown"),
            ("text", "Text"),
            ("pdf", "PDF"),
        ],
        required=True,
    )

    def create(self, vals: dict[str, Any] | Sequence[dict[str, Any]]) -> Any:
        for item in _create_values(vals):
            if item.get("content_type") != "pdf":
                continue
            if stored_filestore_location(item.get("content_location")) is None:
                raise ValidationError(_("PDF documents require a stored file."))
        return Model.create(self, vals)

    @classmethod
    def _check_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if not getattr(recordset, "_ids", None):
            return
        rows = recordset.read(["content_type", "content_location"])
        for row in rows:
            content_type = (
                vals["content_type"] if "content_type" in vals else row.get("content_type")
            )
            if content_type != "pdf":
                continue
            if stored_filestore_location(row.get("content_location")) is None:
                raise ValidationError(_("PDF documents require a stored file."))
