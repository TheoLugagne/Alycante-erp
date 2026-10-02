import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

/**
 * Group edit form — reference for x2many field configuration in `pageDefinition.fields`.
 *
 * Each entry is either a field name string or a field spec object:
 *
 *   { name: string, pos?: 'left' | 'right' | 'full', tab?: string, sequence?: number, widget?: string, options?: { edit?: 'full' | 'link' | 'readonly' }, domain?: unknown[] }
 *
 * **Column placement** (`pos`, generated forms):
 *
 * - omitted — next open cell, left then right (does not backfill a hole left by an explicit `right`)
 * - `left` / `right` — that column
 * - `full` — close the current row and span both columns
 *
 * A relational list (`one2many` with no widget, or any x2many widget ending in `_list`)
 * always spans both columns, even if `pos` says otherwise. Badge widgets stay in a column.
 *
 * **Tabs** (`tab`, generated forms):
 *
 * - omitted — stays in the header grid above the tab bar
 * - a tab id — placed in that tab; the page declares `tabs: [{ id, label, sequence? }]`
 *
 * Tab `sequence` is an integer. Lower comes first. Omitted defaults to `10`. Ties keep
 * declaration order. A declared tab with no visible fields is omitted. Inside a tab,
 * column placement still applies. Save and Cancel stay under the tabs, so one submit
 * covers every tab. An extension can add fields onto a parent tab or add a new tab.
 * Tabs merge by id: the parent label and sequence are kept, then the list is ordered
 * by `sequence`.
 *
 * **Order** (`sequence`, generated forms):
 *
 * - integer; lower comes first; omitted defaults to `10`; ties keep declaration order
 * - scoped to the header or to one tab, so the same number in another region does not
 *   change this region's order
 *
 * Sorting applies only when rendering the form. `fields` stays in declaration order
 * for list and kanban columns.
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
        { name: "name", pos: 'full'},
        { name: "description", pos: 'full'},
        // Link-only editing: pick users from search, no inline cell edits, badge display.
        { name: 'users', widget: 'many2many_badge', options: { edit: 'link' }, pos: 'full' },
        // Full inline editing: editable table rows plus add existing / add row.
        { name: 'model_access', widget: 'one2many_badge', options: { edit: 'full' }, pos: 'full' },
    ],
    type: 'form',
} as const

export default function GroupsForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}