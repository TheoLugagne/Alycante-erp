import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'project.tag.form',
    name: 'Tag',
    type: 'form',
    model: 'project.tag',
    path: '/project/tags/:id',
    fields: [
        {name: 'name', pos: 'left'},
        {name: 'color', pos: 'right'},
        { name: 'project_ids', widget: 'many2many_badge', options: { edit: 'link' } },
    ],
} as const

export default function TagForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}