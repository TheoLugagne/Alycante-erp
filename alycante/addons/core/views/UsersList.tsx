import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.users.list',
    name: 'Users List',
    description: 'Users List',
    model: 'core.users',
    path: '/core/users',
    fields: ['name', 'email', 'is_active', 'is_superuser'],
    search: { name: 'ilike' },
    type: 'list',
} as const

export default function UsersList({ page }: AddonPageProps) {
    return <ModelListPage page={page} />
}