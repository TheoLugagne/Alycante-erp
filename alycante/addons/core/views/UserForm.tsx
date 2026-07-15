import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.users.form',
    name: 'User Form',
    description: 'User Form',
    model: 'core.users',
    path: '/core/users/:id',
    fields: ['name', 'email', 'password', 'is_active', 'is_superuser', 'groups'],
    type: 'form',
} as const

export default function UserForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}