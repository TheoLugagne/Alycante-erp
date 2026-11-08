from __future__ import annotations

from typing import Any

from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields

from .Status import Status

STATUS_TASK_DONE = "project.status_task_done"
STATUS_TASK_IN_PROGRESS = "project.status_task_in_progress"
STATUS_TASK_CANCELLED = "project.status_task_cancelled"

_STATUS_CACHE = "_project_task_status_ids"
_PREVIOUS_PARENTS = "_project_task_previous_parents"
_RELINKED_PARENTS = "_project_task_relinked_parents"
_SYNCING_PARENTS = "_project_task_syncing_parents"


def _as_int_id(value: Any) -> int | None:
    if value is None or value is False or value == "":
        return None
    return int(value)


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
    parent_id = fields.Many2One("project.task", string="Parent Task", ondelete="set null")
    child_ids = fields.One2Many("project.task", inverse="parent_id", string="Subtasks")
    completion_percent = fields.Integer(string="Completion %", default=0, readonly=True)
    blocking_task_ids = fields.Many2Many(
        "project.task",
        relation="project_task_blocking_rel",
        column1="task_id",
        column2="blocking_task_id",
        string="Blocking Tasks",
    )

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
    def _completion_percent(cls, done_count: int, total: int) -> int:
        if total <= 0:
            return 0
        return 100 * int(done_count) // int(total)

    @classmethod
    def _should_auto_done(
        cls,
        *,
        percent: int,
        current_is_done: bool,
        current_is_cancelled: bool,
        blocker_done_flags: list[bool],
    ) -> bool:
        if percent != 100 or current_is_done or current_is_cancelled:
            return False
        if any(not done for done in blocker_done_flags):
            return False
        return True

    @classmethod
    def _validate_status_transition(
        cls,
        *,
        new_is_done: bool,
        child_done_flags: list[bool],
        blocker_done_flags: list[bool],
    ) -> None:
        if not new_is_done:
            return
        if child_done_flags and not all(child_done_flags):
            raise ValidationError(
                _("Cannot set the task to Done while a subtask is not Done.")
            )
        if any(not done for done in blocker_done_flags):
            raise ValidationError(
                _("Cannot set the task to Done while a blocking task is not Done.")
            )

    @classmethod
    def _effective_link_ids(
        cls,
        current_ids: list[int],
        value_present: bool,
        value: Any,
    ) -> list[int]:
        if not value_present:
            return [int(item) for item in current_ids]
        from alycante.orm.commands import (
            _parse_x2many_write_value,
            _resolve_x2many_target_ids,
        )

        commands = _parse_x2many_write_value(value)
        resolved = _resolve_x2many_target_ids({int(item) for item in current_ids}, commands)
        return sorted(resolved)

    @classmethod
    def _status_ids(cls, env: Any) -> dict[str, int | None]:
        context = env.context
        cached = context.get(_STATUS_CACHE) if isinstance(context, dict) else None
        if isinstance(cached, dict):
            return cached

        result: dict[str, int | None] = {}
        for yaml_ref in (
            STATUS_TASK_DONE,
            STATUS_TASK_IN_PROGRESS,
            STATUS_TASK_CANCELLED,
        ):
            found = env["project.status"].search(
                [("yaml_ref", "=", yaml_ref)],
                limit=1,
            )
            result[yaml_ref] = int(found.id) if found else None
        if isinstance(context, dict):
            context[_STATUS_CACHE] = result
        return result

    @classmethod
    def _status_by_task_id(cls, env: Any, task_ids: list[int]) -> dict[int, int | None]:
        ids = [int(task_id) for task_id in task_ids]
        if not ids:
            return {}
        rows = env["project.task"].browse(ids).read(["id", "status_id"])
        return {int(row["id"]): _as_int_id(row.get("status_id")) for row in rows}

    @classmethod
    def _validate_tasks_exist_same_project(
        cls,
        env: Any,
        project_id: int | None,
        task_ids: list[int],
        *,
        missing: str,
        project_message: str,
        require_project_message: str,
    ) -> None:
        if not task_ids:
            return
        if project_id is None:
            raise ValidationError(require_project_message)

        tasks = env["project.task"].browse(task_ids).exists()
        found_ids = set(tasks.ids)
        if any(task_id not in found_ids for task_id in task_ids):
            raise ValidationError(missing)

        rows = tasks.read(["project_id"])
        project_id = int(project_id)
        for row in rows:
            if _as_int_id(row.get("project_id")) != project_id:
                raise ValidationError(project_message)

    @classmethod
    def _validate_parent(
        cls,
        env: Any,
        task_id: int | None,
        project_id: int | None,
        parent_id: int | None,
    ) -> None:
        if parent_id is None:
            return
        if task_id is not None and parent_id == task_id:
            raise ValidationError(_("A task cannot be its own parent."))

        cls._validate_tasks_exist_same_project(
            env,
            project_id,
            [parent_id],
            missing=_("The selected parent task does not exist."),
            project_message=_("The parent task must belong to the same project as the task."),
            require_project_message=_("A parent task requires a project."),
        )
        if task_id is None:
            return

        current: int | None = parent_id
        seen: set[int] = set()
        while current is not None:
            if current == task_id:
                raise ValidationError(_("A task cannot be a descendant of itself."))
            if current in seen:
                break
            seen.add(current)
            rows = env["project.task"].browse(current).read(["parent_id"])
            if not rows:
                break
            current = _as_int_id(rows[0].get("parent_id"))

    @classmethod
    def _ancestor_ids(cls, env: Any, task_id: int) -> set[int]:
        ancestors: set[int] = set()
        rows = env["project.task"].browse(task_id).read(["parent_id"])
        current = _as_int_id(rows[0].get("parent_id")) if rows else None
        while current is not None and current not in ancestors:
            ancestors.add(current)
            rows = env["project.task"].browse(current).read(["parent_id"])
            if not rows:
                break
            current = _as_int_id(rows[0].get("parent_id"))
        return ancestors

    @classmethod
    def _validate_children(
        cls,
        env: Any,
        task_id: int | None,
        project_id: int | None,
        child_ids: list[int],
    ) -> None:
        if task_id is not None and task_id in child_ids:
            raise ValidationError(_("A task cannot be its own subtask."))
        cls._validate_tasks_exist_same_project(
            env,
            project_id,
            child_ids,
            missing=_("The selected subtask does not exist."),
            project_message=_("Subtasks must belong to the same project as the task."),
            require_project_message=_("Subtasks require a project."),
        )
        if task_id is None or not child_ids:
            return
        ancestors = cls._ancestor_ids(env, task_id)
        if any(child_id in ancestors for child_id in child_ids):
            raise ValidationError(
                _("A task cannot have a subtask that is its own ancestor.")
            )

    @classmethod
    def _validate_blocking(
        cls,
        env: Any,
        task_id: int | None,
        project_id: int | None,
        blocking_ids: list[int],
    ) -> None:
        if task_id is not None and task_id in blocking_ids:
            raise ValidationError(_("A task cannot block itself."))
        cls._validate_tasks_exist_same_project(
            env,
            project_id,
            blocking_ids,
            missing=_("The selected blocking task does not exist."),
            project_message=_("Blocking tasks must belong to the same project as the task."),
            require_project_message=_("Blocking tasks require a project."),
        )

    @classmethod
    def _kind_from_status_row(cls, row: dict[str, Any]) -> str | None:
        target_slug = row.get("target_slug")
        if target_slug not in (None, "", "project.task"):
            return None
        yaml_ref = row.get("yaml_ref")
        if yaml_ref == STATUS_TASK_DONE:
            return "done"
        if yaml_ref == STATUS_TASK_IN_PROGRESS:
            return "in_progress"
        if yaml_ref == STATUS_TASK_CANCELLED:
            return "cancelled"
        name = str(row.get("name") or "").strip().casefold()
        if name == "done":
            return "done"
        if name == "in progress":
            return "in_progress"
        if name == "cancelled":
            return "cancelled"
        return None

    @classmethod
    def _status_kind_map(cls, env: Any, status_ids: list[int | None]) -> dict[int, str | None]:
        unique: list[int] = []
        for status_id in status_ids:
            parsed = _as_int_id(status_id)
            if parsed is not None and parsed not in unique:
                unique.append(parsed)
        if not unique:
            return {}
        rows = env["project.status"].browse(unique).read(
            ["id", "yaml_ref", "name", "target_slug"]
        )
        return {int(row["id"]): cls._kind_from_status_row(row) for row in rows}

    @classmethod
    def _validate_done_status(
        cls,
        env: Any,
        *,
        previous_status_id: int | None,
        status_id: int | None,
        child_ids: list[int],
        blocking_ids: list[int],
    ) -> None:
        del previous_status_id
        child_status = cls._status_by_task_id(env, child_ids)
        blocker_status = cls._status_by_task_id(env, blocking_ids)
        kinds = cls._status_kind_map(
            env,
            [status_id, *child_status.values(), *blocker_status.values()],
        )
        if kinds.get(status_id or -1) != "done":
            return
        cls._validate_status_transition(
            new_is_done=True,
            child_done_flags=[
                kinds.get(child_status.get(child_id) or -1) == "done" for child_id in child_ids
            ],
            blocker_done_flags=[
                kinds.get(blocker_status.get(blocker_id) or -1) == "done"
                for blocker_id in blocking_ids
            ],
        )

    @classmethod
    def _validate_task_graph(
        cls,
        env: Any,
        *,
        task_id: int | None,
        project_id: int | None,
        parent_id: int | None,
        child_ids: list[int],
        blocking_ids: list[int],
        previous_status_id: int | None,
        status_id: int | None,
        check_parent: bool,
        check_children: bool,
        check_blocking: bool,
        check_status: bool,
    ) -> None:
        if (check_parent or check_children) and parent_id is not None and parent_id in child_ids:
            raise ValidationError(_("A task cannot be a descendant of itself."))
        if check_parent:
            cls._validate_parent(env, task_id, project_id, parent_id)
        if check_children:
            cls._validate_children(env, task_id, project_id, child_ids)
        if check_blocking:
            cls._validate_blocking(env, task_id, project_id, blocking_ids)
        if check_status:
            cls._validate_done_status(
                env,
                previous_status_id=previous_status_id,
                status_id=status_id,
                child_ids=child_ids,
                blocking_ids=blocking_ids,
            )

    @classmethod
    def _validate_new_task(cls, env: Any, vals: dict[str, Any]) -> None:
        child_ids = cls._effective_link_ids([], "child_ids" in vals, vals.get("child_ids"))
        blocking_ids = cls._effective_link_ids(
            [],
            "blocking_task_ids" in vals,
            vals.get("blocking_task_ids"),
        )
        parent_id = _as_int_id(vals.get("parent_id"))
        cls._validate_task_graph(
            env,
            task_id=None,
            project_id=_as_int_id(vals.get("project_id")),
            parent_id=parent_id,
            child_ids=child_ids,
            blocking_ids=blocking_ids,
            previous_status_id=None,
            status_id=_as_int_id(vals.get("status_id")),
            check_parent=parent_id is not None,
            check_children=bool(child_ids),
            check_blocking=bool(blocking_ids),
            check_status=vals.get("status_id") is not None,
        )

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
            raise ValidationError(_("Task tags require a project."))

        tags = env["project.tag"].browse(ids).exists()
        found_ids = set(tags.ids)
        missing = [tag_id for tag_id in ids if tag_id not in found_ids]
        if missing:
            raise ValidationError(_("The selected tag does not exist."))

        rows = tags.read(["project_ids"])
        project_id = int(project_id)
        for row in rows:
            linked = row.get("project_ids") or []
            if project_id not in linked:
                raise ValidationError(
                    _("Task tags must belong to the same project as the task.")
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
            raise ValidationError(_("A task milestone requires a project."))

        milestone = env["project.milestone"].browse(int(milestone_id)).exists()
        if not milestone:
            raise ValidationError(_("The selected milestone does not exist."))

        rows = milestone.read(["project_id"])
        milestone_project_id = rows[0].get("project_id")
        if milestone_project_id != int(project_id):
            raise ValidationError(
                _("The milestone must belong to the same project as the task.")
            )

    @classmethod
    def _store_completion(cls, env: Any, task_id: int, percent: int) -> None:
        table = cls._table
        if not table:
            return
        with env.cr.cursor() as cursor:
            cursor.execute(
                f'UPDATE "{table}" SET "completion_percent" = %s WHERE id = %s',
                [int(percent), int(task_id)],
            )
        env["project.task"].browse(int(task_id))._cache_update(
            int(task_id),
            {"completion_percent": int(percent)},
        )
        env.cr.commit()

    @classmethod
    def _refresh_parents(cls, env: Any, parent_ids: set[int]) -> None:
        context = env.context if isinstance(env.context, dict) else {}
        syncing: set[int] = context.setdefault(_SYNCING_PARENTS, set())
        pending = {int(parent_id) for parent_id in parent_ids if parent_id and int(parent_id) not in syncing}
        if not pending:
            return

        syncing.update(pending)
        try:
            status_ids = cls._status_ids(env)
            done_id = status_ids[STATUS_TASK_DONE]
            parents = env["project.task"].browse(sorted(pending)).exists()
            if not parents:
                return
            rows = parents.read(["id", "child_ids", "status_id", "blocking_task_ids"])
            child_ids = [
                int(child_id)
                for row in rows
                for child_id in (row.get("child_ids") or [])
            ]
            blocker_ids = [
                int(blocker_id)
                for row in rows
                for blocker_id in (row.get("blocking_task_ids") or [])
            ]
            child_status = cls._status_by_task_id(env, child_ids)
            blocker_status = cls._status_by_task_id(env, blocker_ids)
            for row in rows:
                parent_id = int(row["id"])
                children = [int(child_id) for child_id in (row.get("child_ids") or [])]
                blockers = [int(blocker_id) for blocker_id in (row.get("blocking_task_ids") or [])]
                done_count = (
                    sum(1 for child_id in children if child_status.get(child_id) == done_id)
                    if done_id is not None
                    else 0
                )
                percent = cls._completion_percent(done_count, len(children))
                cls._store_completion(env, parent_id, percent)
                if done_id is None:
                    continue
                current_status = _as_int_id(row.get("status_id"))
                kinds = cls._status_kind_map(
                    env,
                    [current_status, *blocker_status.values()],
                )
                blocker_flags = [
                    kinds.get(blocker_status.get(blocker_id) or -1) == "done"
                    for blocker_id in blockers
                ]
                if not cls._should_auto_done(
                    percent=percent,
                    current_is_done=kinds.get(current_status or -1) == "done",
                    current_is_cancelled=kinds.get(current_status or -1) == "cancelled",
                    blocker_done_flags=blocker_flags,
                ):
                    continue
                try:
                    env["project.task"].browse(parent_id).write({"status_id": done_id})
                except ValidationError:
                    continue
        finally:
            syncing.difference_update(pending)

    @classmethod
    def _refresh_affected_parents(cls, recordset: Any, vals: dict[str, Any]) -> None:
        env = recordset.env
        context = env.context if isinstance(env.context, dict) else {}
        previous = context.pop(_PREVIOUS_PARENTS, {})
        relinked = context.pop(_RELINKED_PARENTS, set())
        parent_ids = {int(parent_id) for parent_id in relinked if parent_id}
        rows = recordset.read(["id", "parent_id"])
        for row in rows:
            task_id = int(row["id"])
            current_parent = _as_int_id(row.get("parent_id"))
            if current_parent is not None:
                parent_ids.add(current_parent)
            old_parent = _as_int_id(previous.get(task_id) if isinstance(previous, dict) else None)
            if old_parent is not None:
                parent_ids.add(old_parent)
            if "child_ids" in vals:
                parent_ids.add(task_id)
        cls._refresh_parents(env, parent_ids)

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
        self._validate_new_task(self.env, vals)
        vals["completion_percent"] = 0
        return super().create(vals)

    @classmethod
    def _check_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        rows = recordset.read(
            ["project_id", "parent_id", "status_id", "child_ids", "blocking_task_ids"]
        )
        previous_parents: dict[int, int | None] = {}
        relinked: set[int] = set()
        for row in rows:
            task_id = int(row["id"])
            previous_parents[task_id] = _as_int_id(row.get("parent_id"))
            project_id = vals["project_id"] if "project_id" in vals else row.get("project_id")
            parent_id = vals["parent_id"] if "parent_id" in vals else row.get("parent_id")
            status_id = vals["status_id"] if "status_id" in vals else row.get("status_id")
            child_ids = cls._effective_link_ids(
                row.get("child_ids") or [],
                "child_ids" in vals,
                vals.get("child_ids"),
            )
            blocking_ids = cls._effective_link_ids(
                row.get("blocking_task_ids") or [],
                "blocking_task_ids" in vals,
                vals.get("blocking_task_ids"),
            )
            if "status_id" in vals:
                Status.validate_for_model(recordset.env, cls._name, _as_int_id(status_id))
            cls._validate_task_graph(
                recordset.env,
                task_id=task_id,
                project_id=_as_int_id(project_id),
                parent_id=_as_int_id(parent_id),
                child_ids=child_ids,
                blocking_ids=blocking_ids,
                previous_status_id=_as_int_id(row.get("status_id")),
                status_id=_as_int_id(status_id),
                check_parent="parent_id" in vals or "project_id" in vals,
                check_children="child_ids" in vals or "project_id" in vals,
                check_blocking="blocking_task_ids" in vals or "project_id" in vals,
                check_status="status_id" in vals,
            )
            if "child_ids" in vals and child_ids:
                child_rows = recordset.env["project.task"].browse(child_ids).read(["id", "parent_id"])
                for child in child_rows:
                    old_parent = _as_int_id(child.get("parent_id"))
                    if old_parent is not None and old_parent != task_id:
                        relinked.add(old_parent)
        context = recordset.env.context
        if isinstance(context, dict):
            context[_PREVIOUS_PARENTS] = previous_parents
            context[_RELINKED_PARENTS] = relinked

    @classmethod
    def _on_create(cls, recordset: Any, vals_list: list[dict[str, Any]]) -> None:
        parent_ids: set[int] = set()
        for vals, record_id in zip(vals_list, recordset.ids):
            parent_id = _as_int_id(vals.get("parent_id"))
            if parent_id is not None:
                parent_ids.add(parent_id)
            if vals.get("child_ids"):
                parent_ids.add(int(record_id))
        cls._refresh_parents(recordset.env, parent_ids)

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

        if any(key in vals for key in ("status_id", "parent_id", "child_ids")):
            cls._refresh_affected_parents(recordset, vals)
