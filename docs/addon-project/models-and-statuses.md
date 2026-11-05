# Project Models, Scoped Statuses & Views

## Purpose & Scope

The `project` addon (`alycante/addons/project/`) defines the core entities for project management (`project.project`, `project.status`, `project.tag`, `project.milestone`, and `project.task`), a shared model-scoped status system (`project.status`) that validates and applies default statuses per target model (`project.project`, `project.task`, `project.milestone`), and the React List/Kanban/Form views for all five models.

## Key Files & Symbols

- `alycante/addons/project/__manifest__.py` — `manifest`: Declares `depends: ["core"]`, pages (`ProjectList.tsx`, `ProjectForm.tsx`, `TaskList.tsx`, `TaskForm.tsx`, `StatusList.tsx`, `StatusForm.tsx`, `StatusCreate.tsx`, `TagList.tsx`, `TagForm.tsx`, `MilestoneList.tsx`, `MilestoneForm.tsx`), menus (`views/menus.yaml`), and data (`data/status.yaml`, `data/tags.yaml`, `data/permissions.yaml`).
- `alycante/addons/project/models/Status.py` — `Status` (`_name = "project.status"`): Model-scoped status with `_compute_target_fields`, `apply_default`, `validate_for_model`, and `target_model` resolution in `create`.
- `alycante/addons/project/models/Project.py` — `Project` (`_name = "project.project"`): Project container model.
- `alycante/addons/project/models/Tag.py` — `Tag` (`_name = "project.tag"`): Color-coded tags linked to projects (`project_project_tag_ids_rel`) and tasks.
- `alycante/addons/project/models/Milestone.py` — `Milestone` (`_name = "project.milestone"`): Project milestones (`project_id`, `due_date`, `status_id`, `task_ids`).
- `alycante/addons/project/data/status.yaml`, `data/tags.yaml`, `data/permissions.yaml` — Seeded statuses, tags, and `Administration` (full CRUD) / `Internal` (read-only) ACLs.
- `alycante/addons/project/views/ProjectList.tsx`, `ProjectForm.tsx`, `TaskList.tsx`, `TaskForm.tsx`, `StatusList.tsx`, `StatusForm.tsx`, `StatusCreate.tsx`, `TagList.tsx`, `TagForm.tsx`, `MilestoneList.tsx`, `MilestoneForm.tsx` — Frontend page definitions and components.

## Architecture & Data Flow

1. **Model-Scoped Statuses (`project.status`)**:
   - Fields:
     - `name` (`fields.Char(required=True)`), `sequence` (`fields.Integer(default=10)`), `color` (`fields.Char(string="Color")`).
     - `target_model_id` (`fields.Many2One("core.model", required=True, ondelete="cascade")`).
     - `target` (`fields.Char(compute="_compute_target_fields", store=True)`): Stored human-readable model description (`core.model.description` or `name`).
     - `target_slug` (`fields.Char(compute="_compute_target_fields", store=True)`): Stored technical model name (e.g. `"project.project"`, `"project.task"`, `"project.milestone"`).
   - **YAML Convenience (`target_model` in `Status.create`)**:
     - `Status.create` strips any passed `target` or `target_slug` keys, and if `target_model_id` is not provided, pops `target_model` (e.g. `target_model: project.task` in `data/status.yaml`), looks up `env["core.model"].search([("name", "=", str(raw_target))], limit=1)`, and populates `vals["target_model_id"]`.
   - **Default Assignment (`Status.apply_default(env, model_name, vals)`)**:
     - Called in `Project.create`, `Milestone.create`, and `Task.create`.
     - If `vals.get("status_id")` is falsy, searches `project.status` for `[("target_slug", "=", model_name)]` with `order="sequence asc", limit=1` and sets `vals["status_id"] = default.id`.
   - **Model Validation (`Status.validate_for_model(env, model_name, status_id)`)**:
     - Called on `create` and `_on_write` (and `_check_write` for `Task`) of `Project`, `Milestone`, and `Task`.
     - Ensures `status_id` exists (`ValidationError("The selected status does not exist.")`) and that its `target_slug == model_name` (`ValidationError("The status must apply to '<model_name>' records, not '<target>'.")`).
   - **Seeded Statuses (`data/status.yaml`)**:
     - `project.project`: `Draft` (seq 10, default), `Active` (20), `On Hold` (30), `Done` (40), `Cancelled` (50).
     - `project.task`: `To Do` (`project.status_task_todo`, seq 10, default), `In Progress` (`project.status_task_in_progress`, 20), `Done` (`project.status_task_done`, 30), `Cancelled` (`project.status_task_cancelled`, 40).
     - `project.milestone`: `Pending` (seq 10, default), `Done` (20).
2. **`project.project`, `project.tag`, and `project.milestone` Models**:
   - `project.project`:
     - Fields: `name` (`required=True`), `description`, `status_id` (`ondelete="restrict"`), `priority` (`low`, `medium` [default], `high`, `urgent`), `start_date`, `end_date`, `responsible_id` (`core.users`, `ondelete="set null"`), `milestone_ids` (`One2Many("project.milestone", inverse="project_id")`), `task_ids` (`One2Many("project.task", inverse="project_id")`), `tag_ids` (`Many2Many("project.tag", relation="project_project_tag_ids_rel")`).
   - `project.tag`:
     - Fields: `name` (`required=True`), `color`, `project_ids` (`Many2Many("project.project", relation="project_project_tag_ids_rel")`).
     - Seeded tags (`data/tags.yaml`): `Bug`, `Feature`, `Improvement`, `Documentation`.
   - `project.milestone`:
     - Fields: `name` (`required=True`), `project_id` (`Many2One("project.project", required=True, ondelete="cascade")`), `due_date`, `status_id` (`ondelete="restrict"`), `description`, `sequence` (`default=10`), `task_ids` (`One2Many("project.task", inverse="milestone_id")`).
3. **Frontend Views & Inline Kanban Configurations**:
   - *Note*: Kanban boards for Projects and Tasks are configured directly via the `kanban` property on `ProjectList.tsx` and `TaskList.tsx` (rendered by `ModelListPage`), rather than separate `ProjectKanban.tsx` or `TaskKanban.tsx` files.
   - `ProjectList.tsx` (`/project/projects`): Lists `name`, `status_id`, `priority`, `start_date`, `end_date`, `responsible_id`, `tag_ids`, and configures `kanban: { groupBy: 'status_id', groupByDomain: [['target_slug', '=', 'project.project']], titleField: 'name', cardFields: ['priority', 'start_date', 'end_date', 'responsible_id'] }`.
   - `ProjectForm.tsx` (`/project/projects/:id`): Form with two tabs (`Tasks` → `task_ids` `one2many_list`, `Milestones` → `milestone_ids` `one2many_list`) and domain filter `[['target_slug', '=', 'project.project']]` on `status_id`.
   - `TaskList.tsx` (`/project/tasks`): Lists task fields with dynamic relational domain `[['project_ids', '=', { ref: 'project_id' }]]` on `tag_ids`, and configures `kanban: { groupBy: 'status_id', groupByDomain: [['target_slug', '=', 'project.task']], titleField: 'name', cardFields: ['priority', 'due_date', 'assignee_id', 'project_id', 'completion_percent', 'tag_ids'] }`.
   - `TaskForm.tsx` (`/project/tasks/:id`): Form with dynamic `{ ref: 'project_id' }` domains on `tag_ids`, `parent_id`, `blocking_task_ids`, and the `Subtasks` tab (`child_ids`).
   - `StatusList.tsx` (`/project/status`), `StatusForm.tsx` (`/project/status/:id`), `StatusCreate.tsx` (`/project/status/new`): Status views (`StatusCreate` omits the read-only computed `target` field).
   - `TagList.tsx` (`/project/tags`), `TagForm.tsx` (`/project/tags/:id`), `MilestoneList.tsx` (`/project/milestones`), `MilestoneForm.tsx` (`/project/milestones/:id`).

## Invariants & Gotchas

- **`ondelete="restrict"` on `status_id`**: `Project.status_id`, `Milestone.status_id`, and `Task.status_id` all use `ondelete="restrict"`. A `project.status` record cannot be deleted while any project, milestone, or task references it.
- **`core.model` Must Exist Before Seeding `project.status`**: `Status.create` resolves `target_model: <model_name>` by querying `env["core.model"]`. During addon installation/upgrade, models are registered in `core.model` before `data/status.yaml` is loaded.
- **Dynamic `{ ref: 'project_id' }` Domains in Views**: `TaskList.tsx` and `TaskForm.tsx` filter `tag_ids`, `parent_id`, `blocking_task_ids`, and `child_ids` by `{ ref: 'project_id' }` on the frontend to match the backend cross-record project consistency checks in `Task.py` (see [`./task-rules.md`](./task-rules.md)).

## How to Extend or Modify

- **Adding a Status for a New Model**:
  1. Add a `status_id = fields.Many2One("project.status", ondelete="restrict")` field to your model.
  2. Call `Status.apply_default(self.env, self._name, vals)` and `Status.validate_for_model(self.env, self._name, vals.get("status_id"))` in `create()`, and `Status.validate_for_model` in `_on_write()`.
  3. Seed status records in YAML with `target_model: <your.model>` and filter `status_id` in your form/list views with `domain: [['target_slug', '=', '<your.model>']]`.
