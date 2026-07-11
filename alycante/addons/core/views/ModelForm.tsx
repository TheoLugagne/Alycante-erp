import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.model.form',
    name: 'Model Form',
    description: 'Model Form',
    model: 'core.model',
    path: '/core/models/:id',
    fields: ['name', 'description', 'module_id'],
    type: 'form',
} as const

export default function ModelForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}