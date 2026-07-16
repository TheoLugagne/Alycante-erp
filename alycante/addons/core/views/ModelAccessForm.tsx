import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.model.access.form',
    name: 'Model Access',
    description: 'Edit model access',
    model: 'core.model.access',
    path: '/core/model/access/:id',
    fields: ['name', 'model_id', 'group_id', 'perm_create', 'perm_read', 'perm_write', 'perm_unlink'],
    type: 'form',
} as const

export default function ModelAccessForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}