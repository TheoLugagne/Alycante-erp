import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'workspace.workspace.list',
  name: 'Workspaces',
  type: 'list',
  model: 'workspace.workspace',
  path: '/workspace/workspaces',
  fields: ['name', 'description'],
} as const

export default function WorkspaceList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
