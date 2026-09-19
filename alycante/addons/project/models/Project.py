from __future__ import annotations

from typing import Any

from alycante.orm import Model, fields

from .Status import Status


class Project(Model):
    _name = "project.project"
    _description = "Project"

    name = fields.Char(required=True)
    description = fields.Text()
    status_id = fields.Many2One("project.status", string="Status", ondelete="restrict")
    priority = fields.Selection(
        [
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("urgent", "Urgent"),
        ],
        default="medium",
    )
    start_date = fields.Date()
    end_date = fields.Date()
    responsible_id = fields.Many2One("core.users", string="Responsible", ondelete="set null")
    milestone_ids = fields.One2Many("project.milestone", inverse="project_id")
    task_ids = fields.One2Many("project.task", inverse="project_id")
    tag_ids = fields.Many2Many(
        "project.tag",
        relation="project_project_tag_ids_rel",
        string="Tags",
    )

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
