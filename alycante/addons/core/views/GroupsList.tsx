import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.groups.list',
    name: 'Groups',
    description: 'Browse groups',
    model: 'core.groups',
    path: '/core/groups',
    fields: ['name', 'description', 'users', 'model_access'],
    search: { name: 'ilike', description: 'ilike' },
    type: 'list',
} as const

export default function GroupsList({ page }: AddonPageProps) {
    return <ModelListPage page={page} />
}