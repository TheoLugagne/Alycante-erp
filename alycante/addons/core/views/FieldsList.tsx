import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.fields.list',
    name: 'Fields',
    description: 'Browse fields',
    model: 'core.field',
    path: '/core/fields',
    fields: ['name', 'model', 'field_type', 'required', 'readonly', 'store', 'index', 'related_model'],
    search: { name: 'ilike', model: 'ilike', field_type: 'ilike', required: 'ilike', readonly: 'ilike', store: 'ilike', index: 'ilike', related_model: 'ilike' },
    type: 'list',
} as const

export default function FieldsList({ page }: AddonPageProps) {
    return <ModelListPage page={page} />
}