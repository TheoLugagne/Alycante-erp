import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.model.access.list',
    name: 'Model Access',
    description: 'Browse model access',
    model: 'core.model.access',
    path: '/core/model/access',
    fields: ['model_id', 'group_id', 'perm_read', 'perm_write', 'perm_create', 'perm_unlink'],
    type: 'list',
    create: false,
} as const

export default function ModelAccessList({ page }: AddonPageProps) {
    return <ModelListPage page={page} />
}