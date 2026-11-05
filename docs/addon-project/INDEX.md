# Project & Project Workspace Addons — Documentation Index

## Overview

The `project` (`alycante/addons/project/`) and `project_workspace` (`alycante/addons/project_workspace/`) addons provide project management capabilities in Alycante: projects, model-scoped statuses, tags, milestones, hierarchical tasks with blocking dependencies and automatic completion rollups, list/kanban/form views, and bidirectional integration with workspaces and inline embedded databases.

Primary codebase locations:
- `alycante/addons/project/` — ORM models (`project.project`, `project.status`, `project.tag`, `project.milestone`, `project.task`), seed data (`data/status.yaml`, `data/tags.yaml`, `data/permissions.yaml`), and React CRUD/Kanban views (`views/`).
- `alycante/addons/project_workspace/` — Bridge addon linking `project.project` ↔ `workspace.workspace` (`models/ProjectWorkspaceExtension.py`, `models/WorkspaceProjectExtension.py`), form extensions (`views/ProjectFormExtension.tsx`, `views/WorkspaceFormExtension.tsx`), and embedded database model shortcuts (`views/EmbeddedDatabaseConfigExtension.tsx`).

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./models-and-statuses.md`](./models-and-statuses.md) | `project.project`, `project.status` (computed `target`/`target_slug`, `apply_default`, `validate_for_model`), `project.tag`, `project.milestone`, seed data, and React list/kanban/form views | Modifying project/milestone/tag/status schemas, adding statuses in YAML, or editing project/task list, kanban, or form views |
| [`./task-rules.md`](./task-rules.md) | `project.task` hierarchy & cycle checks, `blocking_task_ids` dependencies, `"Done"` status transition rules, same-project consistency, `completion_percent` rollup & auto-done cascade, and `env.context` state passing | Debugging task validation errors, modifying subtask completion rollups or auto-Done behavior, or changing task dependency/hierarchy rules |
| [`./workspace-integration.md`](./workspace-integration.md) | `project_workspace` bridge addon: `ProjectWorkspaceExtension`, `WorkspaceProjectExtension`, form view extensions, and `EmbeddedDatabaseConfigExtension` shortcuts | Working on project↔workspace links, modifying the Workspaces tab on Project forms, or updating embedded database shortcuts for project models |
