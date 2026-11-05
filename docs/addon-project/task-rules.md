# Task Hierarchy, Blocking Dependencies & Completion Rollup (`project.task`)

## Purpose & Scope

`alycante/addons/project/models/Task.py` (`project.task`) implements rich domain rules for project tasks: parent/subtask trees with cycle prevention, task blocking dependencies (`blocking_task_ids`), cross-record same-project consistency across parents/subtasks/blockers/milestones/tags, `"Done"` status transition guards, automatic `completion_percent` calculation on parent tasks, and recursive auto-completion (`_should_auto_done`) coordinated via `env.context`.

## Key Files & Symbols

- `alycante/addons/project/models/Task.py` — `Task` (`_name = "project.task"`):
  - Constants: `STATUS_TASK_DONE` (`"project.status_task_done"`), `STATUS_TASK_IN_PROGRESS` (`"project.status_task_in_progress"`), `STATUS_TASK_CANCELLED` (`"project.status_task_cancelled"`), and `env.context` keys `_STATUS_CACHE`, `_PREVIOUS_PARENTS`, `_RELINKED_PARENTS`, `_SYNCING_PARENTS`.
  - Hierarchy & graph validation: `_validate_task_graph`, `_validate_new_task`, `_validate_parent`, `_ancestor_ids`, `_validate_children`, `_validate_blocking`, `_validate_tasks_exist_same_project`, `_effective_link_ids`.
  - Project consistency validation: `_validate_tags_project`, `_validate_milestone_project`.
  - Status transition validation: `_kind_from_status_row`, `_status_kind_map`, `_validate_done_status`, `_validate_status_transition`.
  - Rollup & auto-done engine: `_completion_percent`, `_should_auto_done`, `_store_completion`, `_refresh_parents`, `_refresh_affected_parents`.
  - Lifecycle hooks: `create`, `_check_write`, `_on_create`, `_on_write`.

## Architecture & Data Flow

1. **Parent/Subtask Hierarchy & Cycle Detection**:
   - Fields: `parent_id = fields.Many2One("project.task", ondelete="set null")` and `child_ids = fields.One2Many("project.task", inverse="parent_id")`.
   - `_validate_parent(env, task_id, project_id, parent_id)`:
     - Rejects `parent_id == task_id` (`ValidationError("A task cannot be its own parent.")`).
     - Verifies the parent exists and belongs to `project_id` via `_validate_tasks_exist_same_project`.
     - Walks upward through `parent_id` pointers (`seen: set[int]`). If `current == task_id`, raises `ValidationError("A task cannot be a descendant of itself.")`.
   - `_validate_children(env, task_id, project_id, child_ids)`:
     - Rejects `task_id in child_ids` (`ValidationError("A task cannot be its own subtask.")`).
     - Verifies all `child_ids` exist and belong to `project_id`.
     - Computes `_ancestor_ids(env, task_id)` by walking upward from `task_id`'s current DB `parent_id`. If any `child_id` is in `ancestors`, raises `ValidationError("A task cannot have a subtask that is its own ancestor.")`.
   - In `_validate_task_graph`, if `(check_parent or check_children)` and `parent_id is not None and parent_id in child_ids`, raises `ValidationError("A task cannot be a descendant of itself.")` even before DB writes occur.
2. **Blocking Dependency Graph (`blocking_task_ids`)**:
   - Field:
     ```python
     blocking_task_ids = fields.Many2Many(
         "project.task",
         relation="project_task_blocking_rel",
         column1="task_id",
         column2="blocking_task_id",
         string="Blocking Tasks",
     )
     ```
     *(Note: Only `blocking_task_ids` is defined on `project.task`—representing tasks that block this task. There is no separate `blocked_by_task_ids` inverse field on the model.)*
   - `_validate_blocking(env, task_id, project_id, blocking_ids)`:
     - Rejects `task_id in blocking_ids` (`ValidationError("A task cannot block itself.")`).
     - Verifies all `blocking_ids` exist and belong to `project_id` (`"Blocking tasks must belong to the same project as the task."`).
3. **Cross-Record Project Consistency**:
   - Every task requires `project_id` (`fields.Many2One("project.project", required=True, ondelete="cascade")`).
   - All related records on a task MUST belong to the exact same `project_id`:
     - `parent_id`, `child_ids`, and `blocking_task_ids` → checked in `_validate_tasks_exist_same_project` during `create` (`_validate_new_task`) and `_check_write` (whenever the relational field or `project_id` is in `vals`).
     - `milestone_id` → checked in `_validate_milestone_project` (`milestone.project_id == task.project_id`) during `create` and `_on_write`.
     - `tag_ids` → checked in `_validate_tags_project` (`task.project_id in tag.project_ids`) during `create` and `_on_write`.
4. **Status Recognition & `"Done"` Transition Rules**:
   - `_kind_from_status_row(row)` classifies a `project.status` row (whose `target_slug` is `None`, `""`, or `"project.task"`) into `"done"`, `"in_progress"`, `"cancelled"`, or `None` by matching **either**:
     1. `yaml_ref`: `project.status_task_done`, `project.status_task_in_progress`, `project.status_task_cancelled`, OR
     2. Case-folded `name`: `"done"`, `"in progress"`, `"cancelled"`.
   - `_validate_done_status` / `_validate_status_transition`:
     - Whenever a task's status is set to a `"done"` status (on `create` or `_check_write`), all effective `child_ids` and `blocking_task_ids` are checked:
       - If any subtask in `child_ids` is not `"done"`, raises `ValidationError("Cannot set the task to Done while a subtask is not Done.")`.
       - If any task in `blocking_task_ids` is not `"done"`, raises `ValidationError("Cannot set the task to Done while a blocking task is not Done.")`.
5. **Completion Rollup & Auto-Done Cascade (`_refresh_parents`)**:
   - `completion_percent` (`fields.Integer(default=0, readonly=True)`) is always `0` on `create` (unless children are attached in `_on_create`) and is updated on parent tasks via `_refresh_parents(env, parent_ids)`.
   - For each affected parent task:
     - Counts children whose `status_id` equals the `project.status_task_done` ID (`done_id` from `_status_ids(env)`).
     - Computes `percent = _completion_percent(done_count, len(children))` (`100 * done_count // total`, or `0` if `total <= 0`).
     - Persists `completion_percent` directly via raw SQL (`_store_completion`: `UPDATE "project_task" SET "completion_percent" = %s WHERE id = %s`, updates the ORM cache via `_cache_update`, and commits).
     - Checks `_should_auto_done(percent=percent, current_is_done=..., current_is_cancelled=..., blocker_done_flags=...)`:
       - Returns `True` if and only if `percent == 100`, the parent is not already `"done"`, the parent is not `"cancelled"`, and all of the parent's `blocking_task_ids` are `"done"`.
     - If `_should_auto_done` is `True`, calls `env["project.task"].browse(parent_id).write({"status_id": done_id})` (ignoring `ValidationError` if a constraint blocks the transition), which in turn triggers `_on_write` → `_refresh_affected_parents` to cascade upward to grandparents!
6. **Context State Passing Between `_check_write` and `_on_write`**:
   - When `write(vals)` is called on `project.task`, `_check_write` runs **before** the database rows and x2many links are mutated, whereas `_on_write` runs **after** the mutation.
   - To know which old parent tasks need their `completion_percent` recomputed after a subtask is reparented or unlinked:
     - `_check_write` resolves x2many commands via `_effective_link_ids` (`_parse_x2many_write_value` and `_resolve_x2many_target_ids`) and records two structures in `recordset.env.context`:
       - `context["_project_task_previous_parents"] = {task_id: old_parent_id, ...}` for every task being written.
       - `context["_project_task_relinked_parents"] = set(...)` containing the previous `parent_id` of any child task being reassigned via `vals["child_ids"]`.
     - `_on_write` calls `_refresh_affected_parents`, which `pop`s `_PREVIOUS_PARENTS` and `_RELINKED_PARENTS` from `env.context`, unions them with the tasks' new `parent_id`s (and `task_id` itself if `"child_ids" in vals`), and calls `_refresh_parents(env, parent_ids)`.
   - Inside `_refresh_parents`, `context["_project_task_syncing_parents"]` (`_SYNCING_PARENTS`) tracks currently syncing parent IDs to prevent infinite recursion during multi-level auto-done cascades, and `context["_project_task_status_ids"]` (`_STATUS_CACHE`) caches the `yaml_ref` → status ID lookups.

## Invariants & Gotchas

- **Changing `project_id` on an Existing Task**: Because `_check_write` sets `check_parent = "parent_id" in vals or "project_id" in vals` (and similarly for `check_children`, `check_blocking`, plus `_on_write` checks `milestone_id` and `tag_ids`), changing a task's `project_id` will raise `ValidationError` if the task still has any parent, subtask, blocker, milestone, or tag belonging to the old project.
- **`completion_percent` Uses `STATUS_TASK_DONE` (`yaml_ref`), While `_validate_done_status` Uses `_kind_from_status_row`**: Notice that `_refresh_parents` counts `done_count` by comparing `child_status.get(child_id) == done_id` (where `done_id` is looked up by `yaml_ref = "project.status_task_done"`), whereas `_validate_done_status` and `_should_auto_done` also recognize custom statuses named `"Done"` (case-insensitive) via `_kind_from_status_row`. Keep `project.status_task_done` intact in the database so completion rollups work.
- **Direct SQL in `_store_completion`**: `_store_completion` uses a raw `UPDATE` statement rather than `recordset.write({"completion_percent": percent})` to avoid re-entering `_check_write` / `_on_write` for every percentage update, and only calls `.write({"status_id": done_id})` when `_should_auto_done` is `True`.

## How to Extend or Modify

- **Adding a New Cross-Record Project Constraint on `project.task`**:
  1. Add a `_validate_<field>_project(cls, env, project_id, value)` classmethod on `Task` (`alycante/addons/project/models/Task.py`).
  2. Call it in `Task.create` and in `Task._on_write` when `"<field>" in vals or "project_id" in vals`.
- **Modifying Auto-Done Rules**:
  1. Update `Task._should_auto_done` in `alycante/addons/project/models/Task.py`.
