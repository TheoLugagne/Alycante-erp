import { describe, expect, it } from 'vitest'
import type { FieldMeta } from '@/core/fields/types'
import {
  buildPanelFields,
  listRouteWithFields,
  reorderVisibleColumns,
  sortRecords,
  visibleColumnNames,
  withColumnVisibility,
} from '@/core/listColumns/layout'
import type { ListColumnRecord } from '@/core/api'

function field(name: string, overrides: Partial<FieldMeta> = {}): FieldMeta {
  return {
    name,
    type: 'char',
    string: name,
    required: false,
    readonly: false,
    store: true,
    related_model: null,
    selection: null,
    ...overrides,
  }
}

const stored: ListColumnRecord[] = [
  { field_name: 'name', is_hidden: false, sequence: 20, from_definition: true },
  { field_name: 'priority', is_hidden: true, sequence: 10, from_definition: true },
  { field_name: 'color', is_hidden: false, sequence: 30, from_definition: false },
]

describe('list column layout', () => {
  it('falls back to page fields when no rows are stored', () => {
    expect(visibleColumnNames(null, ['name', 'email'])).toEqual(['name', 'email'])
    expect(visibleColumnNames([], ['name'])).toEqual(['name'])
  })

  it('shows stored columns in sequence and skips hidden ones', () => {
    expect(visibleColumnNames(stored, ['name', 'priority'])).toEqual(['name', 'color'])
  })

  it('lists declared fields first and other stored fields unchecked', () => {
    const panel = buildPanelFields(
      [
        field('notes', { string: 'Notes' }),
        field('name', { string: 'Name' }),
        field('line_ids', { type: 'one2many', string: 'Lines' }),
        field('id', { type: 'integer', string: 'ID' }),
        field('active', { string: 'Active', store: false }),
      ],
      ['name'],
      null,
    )

    expect(panel.map((item) => [item.name, item.checked])).toEqual([
      ['name', true],
      ['notes', false],
    ])
  })

  it('keeps a declared one2many in the panel', () => {
    const panel = buildPanelFields(
      [field('line_ids', { type: 'one2many', string: 'Lines' })],
      ['line_ids'],
      null,
    )

    expect(panel).toEqual([{ name: 'line_ids', label: 'Lines', checked: true }])
  })

  it('hides a column and appends a newly shown field', () => {
    const hidden = withColumnVisibility(stored, ['name', 'priority'], 'name', false)
    expect(hidden.find((row) => row.field_name === 'name')?.is_hidden).toBe(true)

    const added = withColumnVisibility(null, ['name'], 'notes', true)
    expect(added.map((row) => [row.field_name, row.is_hidden, row.sequence])).toEqual([
      ['name', false, 10],
      ['notes', false, 20],
    ])
  })

  it('moves a visible column and keeps hidden columns', () => {
    const next = reorderVisibleColumns(stored, ['name', 'priority'], 'color', 'name')
    const byName = Object.fromEntries(next.map((row) => [row.field_name, row]))

    expect(byName.color.sequence).toBeLessThan(byName.name.sequence)
    expect(byName.priority.is_hidden).toBe(true)
    expect(visibleColumnNames(next, [])).toEqual(['color', 'name'])
  })

  it('adds extra visible fields to the list request', () => {
    expect(listRouteWithFields('/api/project/tasks/', ['name'], ['name'])).toBe(
      '/api/project/tasks/',
    )
    expect(listRouteWithFields('/api/project/tasks/', ['name'], ['name', 'color'])).toBe(
      '/api/project/tasks/?fields=color',
    )
    expect(
      listRouteWithFields('/api/project/tasks/?name=Ada', ['name'], ['color']),
    ).toBe('/api/project/tasks/?name=Ada&fields=color')
  })
})

describe('sortRecords', () => {
  const rows = [
    { id: 2, name: 'Bea', owner_id: { id: 1, display_name: 'Zoe' } },
    { id: 1, name: 'Ada', owner_id: { id: 2, display_name: 'Amy' } },
    { id: 3, name: null, owner_id: null },
  ]

  it('sorts text ascending and keeps empty values last', () => {
    expect(sortRecords(rows, { field: 'name', direction: 'asc' }).map((row) => row.id)).toEqual([
      1, 2, 3,
    ])
  })

  it('sorts relational values by display name descending', () => {
    expect(
      sortRecords(rows, { field: 'owner_id', direction: 'desc' }).map((row) => row.id),
    ).toEqual([2, 1, 3])
  })

  it('sorts numbers', () => {
    const numbered = [
      { id: 1, sequence: 30 },
      { id: 2, sequence: 10 },
    ]
    expect(sortRecords(numbered, { field: 'sequence', direction: 'asc' }).map((row) => row.id)).toEqual([
      2, 1,
    ])
  })
})
