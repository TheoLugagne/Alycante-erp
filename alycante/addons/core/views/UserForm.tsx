import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.users.detail',
    name: 'User Details',
    description: 'User Details',
    model: 'core.users',
    path: '/core/users/:id',
    fields: ['name', 'email', 'is_active', 'is_superuser'],
    type: 'form',
} as const

export default function UserForm({ page }: AddonPageProps) {
    return <ModelDetailPage page={page} />
}