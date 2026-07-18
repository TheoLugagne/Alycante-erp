import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'core.fields.list',
    name: 'Fields',
    description: 'Browse fields',
    model: 'core.field',
    path: '/core/fields',
    fields: ['name', 'model_id', 'field_type', 'required', 'readonly', 'store', 'index', 'related_model_id'],
    search: { name: 'ilike', model_id: 'ilike', field_type: 'ilike', required: 'ilike', readonly: 'ilike', store: 'ilike', index: 'ilike', related_model_id: 'ilike' },
    type: 'list',
} as const

export default function FieldsList({ page }: AddonPageProps) {
    return <ModelListPage page={page} />
}