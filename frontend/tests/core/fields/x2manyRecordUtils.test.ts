import { describe, expect, it } from 'vitest'
import {
  buildX2ManyValueFromRecords,
  createEmptyX2ManyRecord,
  findInverseFieldName,
  isNewX2ManyRecordId,
  mergePreservedX2ManyRecord,
  nextTempX2ManyRecordId,
  persistedX2ManyIds,
  recordsForX2ManyCellEdit,
} from '@/core/fields/relational/x2manyRecordUtils'
import type { FieldMeta } from '@/core/fields/types'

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

describe('x2manyRecordUtils', () => {
  it('tracks temporary negative ids', () => {
    expect(isNewX2ManyRecordId(-1)).toBe(true)
    expect(isNewX2ManyRecordId(3)).toBe(false)
    expect(persistedX2ManyIds([3, -1, 5])).toEqual([3, 5])
  })

  it('generates decreasing temp ids', () => {
    expect(nextTempX2ManyRecordId([])).toBe(-1)
    expect(nextTempX2ManyRecordId([{ id: -1 }, { id: 2 }])).toBe(-2)
  })

  it('builds x2many values from mixed rows', () => {
    expect(
      buildX2ManyValueFromRecords([
        { id: 2, name: 'Existing' },
        { id: -1, perm_read: true },
      ]),
    ).toEqual({
      ids: [2],
      count: 2,
      records: [
        { id: 2, name: 'Existing' },
        { id: -1, perm_read: true },
      ],
    })
  })

  it('creates empty draft rows with field defaults', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['perm_read', field('perm_read', { type: 'boolean', default: true })],
      ['perm_write', field('perm_write', { type: 'boolean', default: false })],
      ['model_id', field('model_id', { type: 'many2one' })],
    ])

    expect(createEmptyX2ManyRecord(-1, ['perm_read', 'perm_write', 'model_id'], fieldsByName)).toEqual({
      id: -1,
      perm_read: true,
      perm_write: false,
      model_id: null,
    })
  })

  it('falls back to type defaults when field default is absent', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['perm_read', field('perm_read', { type: 'boolean' })],
      ['note', field('note', { type: 'char' })],
    ])

    expect(createEmptyX2ManyRecord(-1, ['perm_read', 'note'], fieldsByName)).toEqual({
      id: -1,
      perm_read: false,
      note: '',
    })
  })

  it('finds inverse many2one field for one2many creates', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['group_id', field('group_id', { type: 'many2one', related_model: 'core.groups' })],
      ['model_id', field('model_id', { type: 'many2one', related_model: 'core.model' })],
    ])

    expect(findInverseFieldName(fieldsByName, 'core.groups')).toBe('group_id')
  })

  it('preserves many2one display values when saved rows omit them', () => {
    const merged = mergePreservedX2ManyRecord(
      { id: -1, name: 'Task', milestone_id: { id: 8, display_name: 'Sprint 1' } },
      { id: 42, name: 'Task', project_id: 5 },
    )

    expect(merged).toEqual({
      id: 42,
      name: 'Task',
      project_id: 5,
      milestone_id: { id: 8, display_name: 'Sprint 1' },
    })
  })

  it('merges embedded row edits with fetched rows for cell updates', () => {
    const rows = [{ id: 9, name: 'Task', assignee_id: null, milestone_id: null }]
    const value = {
      ids: [9],
      count: 1,
      records: [{ id: 9, milestone_id: { id: 8, display_name: 'Sprint 1' } }],
    }

    const baseRecords = recordsForX2ManyCellEdit(rows, value)
    const nextRecords = baseRecords.map((record) =>
      record.id === 9
        ? { ...record, assignee_id: { id: 2, display_name: 'Bob' } }
        : record,
    )

    expect(nextRecords[0]).toEqual({
      id: 9,
      name: 'Task',
      milestone_id: { id: 8, display_name: 'Sprint 1' },
      assignee_id: { id: 2, display_name: 'Bob' },
    })
  })

  it('keeps unedited rows when embedded records only contain edited rows', () => {
    const rows = [
      { id: 9, name: 'Task A', milestone_id: null },
      { id: 10, name: 'Task B', milestone_id: null },
    ]
    const value = {
      ids: [9, 10],
      count: 2,
      records: [{ id: 9, milestone_id: { id: 8, display_name: 'Sprint 1' } }],
    }

    expect(recordsForX2ManyCellEdit(rows, value)).toEqual([
      {
        id: 9,
        name: 'Task A',
        milestone_id: { id: 8, display_name: 'Sprint 1' },
      },
      { id: 10, name: 'Task B', milestone_id: null },
    ])
  })
})
