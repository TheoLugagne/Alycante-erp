import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.model.access.form',
    name: 'Model Access',
    description: 'Edit model access',
    model: 'core.model.access',
    path: '/core/model/access/:id',
    fields: [
        { name: 'name', pos: 'full'},
        { name: 'model_id', pos: 'left'},
        { name: 'group_id', pos: 'right'},
        { name: 'perm_create', pos: 'left'},
        { name: 'perm_read', pos: 'right'},
        { name: 'perm_write', pos: 'left'},
        { name: 'perm_unlink', pos: 'right'},
    ],
    type: 'form',
} as const

export default function ModelAccessForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}