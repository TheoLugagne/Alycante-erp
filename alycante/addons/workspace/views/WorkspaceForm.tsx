import { useEffect, useState } from 'react'
import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'
import { useParams } from 'react-router-dom'
import { WorkspaceShellHeader } from './WorkspaceShellHeader'
import { fetchWorkspaceRecord } from './workspaceApi'

export const pageDefinition = {
  id: 'workspace.workspace.form',
  name: 'Workspace',
  type: 'form',
  model: 'workspace.workspace',
  path: '/workspace/workspaces/:id',
  fields: [
    'name',
    'description',
    {
      name: 'template_ids',
      widget: 'one2many_list',
      options: { edit: 'full' },
    },
    {
      name: 'property_definition_ids',
      widget: 'one2many_list',
      options: { edit: 'full' },
    },
  ],
} as const

export default function WorkspaceForm({ page }: AddonPageProps) {
  const { id } = useParams<{ id: string }>()
  const workspaceId = id && id !== 'new' ? id : null
  const [workspaceName, setWorkspaceName] = useState('Workspace')

  useEffect(() => {
    if (workspaceId == null) {
      return
    }

    void fetchWorkspaceRecord(Number(workspaceId))
      .then((record) => setWorkspaceName(String(record.name ?? 'Workspace')))
      .catch(() => {
        setWorkspaceName('Workspace')
      })
  }, [workspaceId])

  return (
    <div className="workspace-page workspace-form-page">
      {workspaceId != null ? (
        <WorkspaceShellHeader
          title={workspaceName}
          subtitle="Workspace settings"
          workspaceId={workspaceId}
          activeView="settings"
        />
      ) : null}
      <ModelFormPage
        page={page}
        stayOnPage
        afterSave={(saved) => setWorkspaceName(String(saved.name ?? 'Workspace'))}
      />
    </div>
  )
}
