import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

/**
 * Group edit form — reference for x2many field configuration in `pageDefinition.fields`.
 *
 * Each entry is either a field name string or a field spec object:
 *
 *   { name: string, widget?: string, options?: { edit?: 'full' | 'link' | 'readonly' }, domain?: unknown[] }
 *
 * **Edit modes** (`options.edit`, default `full` in form edit context):
 *
 * | Mode       | Inline cell edit | Add / remove | Display                          |
 * |------------|------------------|--------------|----------------------------------|
 * | `full`     | yes              | yes          | table (inline editable rows)     |
 * | `link`     | no               | yes          | table or badges (widget-dependent) |
 * | `readonly` | no               | no           | same as detail view              |
 *
 * Model-level `field.readonly` always forces readonly regardless of `options.edit`.
 *
 * **Display widgets** (optional, affects layout in link/readonly modes):
 *
 * - `one2many_list` — table with comodel columns
 * - `many2many_badge` — compact badge chips
 *
 * Without an explicit widget, one2many defaults to a table and many2many to badges.
 */
export const pageDefinition = {
    id: 'core.groups.form',
    name: 'Group',
    description: 'Edit group',
    model: 'core.groups',
    path: '/core/groups/:id',
    fields: [
        'name',
        'description',
        // Link-only editing: pick users from search, no inline cell edits, badge display.
        { name: 'users', widget: 'many2many_badge', options: { edit: 'link' } },
        // Full inline editing: editable table rows plus add existing / add row.
        { name: 'model_access', widget: 'one2many_badge', options: { edit: 'readonly' } },
    ],
    type: 'form',
} as const

export default function GroupsForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}