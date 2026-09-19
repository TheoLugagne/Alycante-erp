from __future__ import annotations

from typing import Any

from alycante.exceptions import ValidationError
from alycante.orm import Model, fields

from .Status import Status


class Task(Model):
    _name = "project.task"
    _description = "Project Task"

    name = fields.Char(required=True)
    description = fields.Text()
    project_id = fields.Many2One("project.project", required=True, ondelete="cascade")
    milestone_id = fields.Many2One("project.milestone", ondelete="set null")
    assignee_id = fields.Many2One("core.users", string="Assignee", ondelete="set null")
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
    due_date = fields.Date()
    sequence = fields.Integer(default=10)
    tag_ids = fields.Many2Many("project.tag", string="Tags")

    @classmethod
    def _m2m_ids(cls, value: Any) -> list[int]:
        if value is None or value == "":
            return []
        if isinstance(value, int):
            return [int(value)]
        if isinstance(value, (list, tuple, set)):
            return [int(item) for item in value if not isinstance(item, (list, tuple))]
        return []

    @classmethod
    def _validate_tags_project(
        cls,
        env: Any,
        project_id: int | None,
        tag_ids: list[int] | None,
    ) -> None:
        ids = [int(tag_id) for tag_id in tag_ids or []]
        if not ids:
            return
        if project_id is None:
            raise ValidationError("Task tags require a project.")

        tags = env["project.tag"].browse(ids).exists()
        found_ids = set(tags.ids)
        missing = [tag_id for tag_id in ids if tag_id not in found_ids]
        if missing:
            raise ValidationError("The selected tag does not exist.")

        rows = tags.read(["project_ids"])
        project_id = int(project_id)
        for row in rows:
            linked = row.get("project_ids") or []
            if project_id not in linked:
                raise ValidationError(
                    "Task tags must belong to the same project as the task."
                )

    @classmethod
    def _validate_milestone_project(
        cls,
        env: Any,
        project_id: int | None,
        milestone_id: int | None,
    ) -> None:
        if milestone_id is None:
            return
        if project_id is None:
            raise ValidationError("A task milestone requires a project.")

        milestone = env["project.milestone"].browse(int(milestone_id)).exists()
        if not milestone:
            raise ValidationError("The selected milestone does not exist.")

        rows = milestone.read(["project_id"])
        milestone_project_id = rows[0].get("project_id")
        if milestone_project_id != int(project_id):
            raise ValidationError(
                "The milestone must belong to the same project as the task."
            )

    def create(self, vals: dict[str, Any]) -> Any:
        Status.apply_default(self.env, self._name, vals)
        Status.validate_for_model(self.env, self._name, vals.get("status_id"))
        self._validate_milestone_project(
            self.env,
            vals.get("project_id"),
            vals.get("milestone_id"),
        )
        self._validate_tags_project(
            self.env,
            vals.get("project_id"),
            self._m2m_ids(vals.get("tag_ids")),
        )
        return super().create(vals)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if "milestone_id" in vals or "project_id" in vals:
            rows = recordset.read(["project_id", "milestone_id"])
            for row in rows:
                project_id = vals.get("project_id", row.get("project_id"))
                milestone_id = vals.get("milestone_id", row.get("milestone_id"))
                cls._validate_milestone_project(recordset.env, project_id, milestone_id)

        if "status_id" in vals:
            rows = recordset.read(["status_id"])
            for row in rows:
                status_id = vals.get("status_id", row.get("status_id"))
                Status.validate_for_model(recordset.env, cls._name, status_id)

        if "tag_ids" in vals or "project_id" in vals:
            rows = recordset.read(["project_id", "tag_ids"])
            for row in rows:
                project_id = vals.get("project_id", row.get("project_id"))
                tag_ids = row.get("tag_ids") or []
                cls._validate_tags_project(recordset.env, project_id, tag_ids)
