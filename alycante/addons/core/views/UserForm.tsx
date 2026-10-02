import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.users.form',
    name: 'User Form',
    description: 'User Form',
    model: 'core.users',
    path: '/core/users/:id',
    fields: [
        { name: 'name', pos: 'full'},
        { name: 'email', pos: 'full'},
        { name: 'password', pos: 'full'},
        { name: 'is_superuser', pos: 'right'},
        { name: 'is_active', pos: 'left'},
        { name: 'groups', widget: 'many2many_badge', options: { edit: 'link' }, pos: 'full' },
    ],
    type: 'form',
} as const

export default function UserForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}