export const pageDefinition = {
  id: 'project_workspace.project.form',
  inherit: 'project.project.form',
  fields: [
    {
      name: 'workspace_ids',
      widget: 'one2many_list',
      options: { edit: 'link' },
      tab: 'project_workspace.project.form.tab.workspaces',
    },
  ],
  tabs: [
    { id: 'project_workspace.project.form.tab.workspaces', label: 'Workspaces', sequence: 15 },
  ],
  sequence: 10,
} as const
