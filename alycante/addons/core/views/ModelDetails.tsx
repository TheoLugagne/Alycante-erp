import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.model.detail',
    name: 'Model Details',
    description: 'Model Details',
    model: 'core.model',
    path: '/core/models/:id',
    fields: ['name', 'description', 'module_id'],
    type: 'detail',
} as const

export default function ModelDetails({ page }: AddonPageProps) {
    return <ModelDetailPage page={page} />
}