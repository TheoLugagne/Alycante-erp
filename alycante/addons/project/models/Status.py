from __future__ import annotations

from typing import Any

from alycante.decorators import depends
from alycante.exceptions import ValidationError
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
    def _resolve_target_model_id(cls, env: Any, model_name: str) -> int:
        existing = env["core.model"].search([("name", "=", model_name)], limit=1)
        if existing:
            return int(existing.id)

        model_cls = env.registry.get(model_name)
        if model_cls is None:
            raise ValidationError(f"Unknown target model {model_name!r}.")

        created = env["core.model"].create(
            {
                "name": model_name,
                "table": model_cls._table,
                "description": getattr(model_cls, "_description", None),
            }
        )
        return int(created.id)

    @classmethod
    def apply_default(cls, env: Any, model_name: str, vals: dict[str, Any]) -> None:
        if vals.get("status_id"):
            return

        default = env[cls._name].search(
            [("target_slug", "=", model_name.rsplit(".", 1)[-1])],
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
            raise ValidationError("The selected status does not exist.")

        rows = status.read(["target_slug", "target"])
        row = rows[0]
        expected_slug = model_name.rsplit(".", 1)[-1]
        if row.get("target_slug") != expected_slug:
            raise ValidationError(
                f"The status must apply to {model_name!r} records, not {row.get('target')!r}."
            )

    def create(self, vals: dict[str, Any]) -> Any:
        vals = dict(vals)
        vals.pop("target", None)
        vals.pop("target_slug", None)

        if not vals.get("target_model_id"):
            raw_target = vals.pop("target_model", None)
            if raw_target is not None:
                vals["target_model_id"] = self._resolve_target_model_id(
                    self.env,
                    str(raw_target),
                )

        if not vals.get("target_model_id"):
            raise ValidationError("Status requires target_model_id or target_model.")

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
            status.target_slug = model_name.rsplit(".", 1)[-1] if model_name else None
