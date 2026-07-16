import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.groups.form',
    name: 'Group',
    description: 'Edit group',
    model: 'core.groups',
    path: '/core/groups/:id',
    fields: ['name', 'description', 'users', 'model_access'],
    type: 'form',
} as const

export default function GroupsForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}