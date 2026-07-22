import { registerEmbeddedModelShortcuts } from '@/core/embeddedDatabase/registry'

registerEmbeddedModelShortcuts([
  {
    model: 'project.task',
    label: 'Project tasks',
    viewType: 'kanban',
    fields: ['name', 'status_id', 'priority', 'due_date', 'assignee_id', 'project_id'],
    domain: [],
  },
  {
    model: 'project.project',
    label: 'Projects',
    viewType: 'table',
    fields: ['name', 'status_id', 'priority', 'responsible_id'],
    domain: [],
  },
  {
    model: 'project.milestone',
    label: 'Milestones',
    viewType: 'table',
    fields: ['name', 'project_id', 'due_date', 'status'],
    domain: [],
  },
])

export const pageDefinition = {
  id: 'project_workspace.embedded-database.config',
  inherit: 'workspace.embedded-database.config',
  sequence: 10,
} as const
