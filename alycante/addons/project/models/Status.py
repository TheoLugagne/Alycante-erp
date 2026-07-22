from __future__ import annotations

from typing import Any

from alycante.exceptions import ValidationError
from alycante.orm import Model, fields

TARGET_BY_MODEL = {
    "project.project": "project",
    "project.task": "task",
    "project.milestone": "milestone",
}


class Status(Model):
    _name = "project.status"
    _description = "Status"

    name = fields.Char(required=True)
    target = fields.Selection(
        [
            ("project", "Project"),
            ("task", "Task"),
            ("milestone", "Milestone"),
        ],
        required=True,
        index=True,
    )
    sequence = fields.Integer(default=10)
    color = fields.Char(string="Color")

    @classmethod
    def target_for_model(cls, model_name: str) -> str:
        target = TARGET_BY_MODEL.get(model_name)
        if target is None:
            raise ValidationError(f"No status target configured for model {model_name!r}.")
        return target

    @classmethod
    def apply_default(cls, env: Any, model_name: str, vals: dict[str, Any]) -> None:
        if vals.get("status_id"):
            return
        target = cls.target_for_model(model_name)
        default = env[cls._name].search([("target", "=", target)], order="sequence asc", limit=1)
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

        expected = cls.target_for_model(model_name)
        status = env[cls._name].browse(int(status_id)).exists()
        if not status:
            raise ValidationError("The selected status does not exist.")

        rows = status.read(["target"])
        if rows[0].get("target") != expected:
            raise ValidationError(
                f"The status must apply to {expected} records, not {rows[0].get('target')!r}."
            )
