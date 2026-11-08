from __future__ import annotations

from typing import Any

from alycante.decorators import depends
from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields


class Status(Model):
    _name = "project.status"
    _description = "Status"

    name = fields.Char(required=True)
    target_model_id = fields.Many2One("core.model", required=True, ondelete="cascade")
    target = fields.Char(
        compute="_compute_target_fields",
        store=True,
    )
    target_slug = fields.Char(
        compute="_compute_target_fields",
        store=True,
    )
    sequence = fields.Integer(default=10)
    color = fields.Char(string="Color")

    @classmethod
    def apply_default(cls, env: Any, model_name: str, vals: dict[str, Any]) -> None:
        if vals.get("status_id"):
            return

        default = env[cls._name].search(
            [("target_slug", "=", model_name)],
            order="sequence asc",
            limit=1,
        )
        if default:
            vals["status_id"] = default.id

    @classmethod
    def validate_for_model(
        cls,
        env: Any,
        model_name: str,
        status_id: int | None,
    ) -> None:
        if status_id is None:
            return

        status = env[cls._name].browse(int(status_id)).exists()
        if not status:
            raise ValidationError(_("The selected status does not exist."))

        rows = status.read(["target_slug", "target"])
        row = rows[0]
        if row.get("target_slug") != model_name:
            raise ValidationError(
                _(
                    "The status must apply to %(model_name)r records, not %(target)r."
                )
                % {"model_name": model_name, "target": row.get("target")}
            )

    def create(self, vals: dict[str, Any]) -> Any:
        vals = dict(vals)
        vals.pop("target", None)
        vals.pop("target_slug", None)

        if not vals.get("target_model_id"):
            raw_target = vals.pop("target_model", None)
            if raw_target is not None:
                existing = self.env["core.model"].search(
                    [("name", "=", str(raw_target))],
                    limit=1,
                )
                if not existing:
                    raise ValidationError(
                        _("Unknown target model %(target)r.") % {"target": str(raw_target)}
                    )
                vals["target_model_id"] = int(existing.id)

        if not vals.get("target_model_id"):
            raise ValidationError(_("Status requires target_model_id or target_model."))

        return super().create(vals)

    @depends("target_model_id")
    def _compute_target_fields(self) -> None:
        for status in self:
            if not status.target_model_id:
                status.target = None
                status.target_slug = None
                continue

            rows = status.env["core.model"].browse(status.target_model_id).read(["name", "description"])
            row = rows[0] if rows else {}
            model_name = row.get("name")
            status.target = row.get("description") or model_name
            status.target_slug = model_name
