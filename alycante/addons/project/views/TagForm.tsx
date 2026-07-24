import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'project.tag.form',
    name: 'Tag',
    type: 'form',
    model: 'project.tag',
    path: '/project/tags/:id',
    fields: [
        'name',
        'color',
    ],
} as const

export default function TagForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}