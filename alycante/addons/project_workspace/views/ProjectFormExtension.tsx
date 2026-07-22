export const pageDefinition = {
  id: 'project_workspace.project.form',
  inherit: 'project.project.form',
  fields: [
    {
      name: 'workspace_ids',
      widget: 'one2many_list',
      options: { edit: 'link' },
    },
  ],
  sequence: 10,
} as const
