from __future__ import annotations

from typing import Any

from alycante.orm import Model, fields

from .Status import Status


class Milestone(Model):
    _name = "project.milestone"
    _description = "Project Milestone"

    name = fields.Char(required=True)
    project_id = fields.Many2One("project.project", required=True, ondelete="cascade")
    due_date = fields.Date()
    status_id = fields.Many2One("project.status", string="Status", ondelete="restrict")
    description = fields.Text()
    sequence = fields.Integer(default=10)
    task_ids = fields.One2Many("project.task", inverse="milestone_id")

    def create(self, vals: dict[str, Any]) -> Any:
        Status.apply_default(self.env, self._name, vals)
        Status.validate_for_model(self.env, self._name, vals.get("status_id"))
        return super().create(vals)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if "status_id" not in vals:
            return

        rows = recordset.read(["status_id"])
        for row in rows:
            status_id = vals.get("status_id", row.get("status_id"))
            Status.validate_for_model(recordset.env, cls._name, status_id)
