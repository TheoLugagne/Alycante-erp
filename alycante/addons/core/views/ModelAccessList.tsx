import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.model.access.list',
    name: 'Model Access',
    description: 'Browse model access',
    model: 'core.model.access',
    path: '/core/model/access',
    fields: ['name', 'model', 'group', 'permission'],
    search: { name: 'ilike', model: 'ilike', group: 'ilike', permission: 'ilike' },
    type: 'list',
} as const

export default function ModelAccessList({ page }: AddonPageProps) {
    return <ModelListPage page={page} />
}