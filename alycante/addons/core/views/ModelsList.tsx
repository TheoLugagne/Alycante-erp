import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.models.list',
    name: 'Models List',
    description: 'Models List',
    model: 'core.model',
    path: '/core/models',
    fields: ['name', 'description', 'inherits', 'fields'],
    type: 'list',
} as const

export default function ModelsList({ page }: AddonPageProps) {
    return <ModelListPage page={page} />
}