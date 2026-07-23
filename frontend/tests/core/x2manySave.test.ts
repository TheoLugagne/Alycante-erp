import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { FieldMeta } from '@/core/fields/types'
import { saveNestedX2ManyRecords } from '@/core/x2manySave'

const createModelRecord = vi.fn()
const patchModelRecord = vi.fn()
const fetchModelFields = vi.fn()

vi.mock('@/core/api', () => ({
  createModelRecord: (...args: unknown[]) => createModelRecord(...args),
  patchModelRecord: (...args: unknown[]) => patchModelRecord(...args),
  fetchModelFields: (...args: unknown[]) => fetchModelFields(...args),
}))

function field(name: string, overrides: Partial<FieldMeta> = {}): FieldMeta {
  return {
    name,
    type: 'many2many',
    string: name,
    required: false,
    readonly: false,
    store: true,
    related_model: 'project.tag',
    selection: null,
    ...overrides,
  }
}

describe('saveNestedX2ManyRecords', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchModelFields.mockResolvedValue([
      {
        name: 'name',
        type: 'char',
        string: 'Name',
        required: true,
        readonly: false,
        store: true,
        related_model: null,
        selection: null,
      },
      {
        name: 'color',
        type: 'char',
        string: 'Color',
        required: false,
        readonly: false,
        store: true,
        related_model: null,
        selection: null,
      },
    ])
  })

  it('does not patch many2many comodel records when links change', async () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['tag_ids', field('tag_ids', { type: 'many2many', related_model: 'project.tag' })],
    ])

    const result = await saveNestedX2ManyRecords(
      {
        tag_ids: {
          ids: [1, 2],
          count: 2,
          records: [
            { id: 1, display_name: 'Bug', name: 'Bug' },
            { id: 2, display_name: 'Feature', name: 'Feature' },
          ],
        },
      },
      {
        tag_ids: {
          ids: [1],
          count: 1,
          records: [{ id: 1, display_name: 'Bug', name: 'Bug' }],
        },
      },
      fieldsByName,
      ['tag_ids'],
      { parentModelName: 'project.project', parentRecordId: 5 },
    )

    expect(patchModelRecord).not.toHaveBeenCalled()
    expect(createModelRecord).not.toHaveBeenCalled()
    expect(result.tag_ids).toEqual({
      ids: [1, 2],
      count: 2,
      records: [
        { id: 1, display_name: 'Bug', name: 'Bug' },
        { id: 2, display_name: 'Feature', name: 'Feature' },
      ],
    })
  })

  it('does not patch one2many records linked via add existing', async () => {
    fetchModelFields.mockResolvedValue([
      {
        name: 'name',
        type: 'char',
        string: 'Name',
        required: true,
        readonly: false,
        store: true,
        related_model: null,
        selection: null,
      },
      {
        name: 'project_id',
        type: 'many2one',
        string: 'Project',
        required: false,
        readonly: false,
        store: true,
        related_model: 'project.project',
        selection: null,
      },
    ])

    const fieldsByName = new Map<string, FieldMeta>([
      [
        'task_ids',
        field('task_ids', {
          type: 'one2many',
          related_model: 'project.task',
        }),
      ],
    ])

    await saveNestedX2ManyRecords(
      {
        task_ids: {
          ids: [9],
          count: 1,
          records: [{ id: 9, display_name: 'New task', name: 'New task' }],
        },
      },
      { task_ids: { ids: [], count: 0, records: [] } },
      fieldsByName,
      ['task_ids'],
      { parentModelName: 'project.project', parentRecordId: 5 },
    )

    expect(patchModelRecord).not.toHaveBeenCalled()
    expect(createModelRecord).not.toHaveBeenCalled()
  })

  it('patches one2many records that were already linked and edited inline', async () => {
    fetchModelFields.mockResolvedValue([
      {
        name: 'name',
        type: 'char',
        string: 'Name',
        required: true,
        readonly: false,
        store: true,
        related_model: null,
        selection: null,
      },
    ])

    patchModelRecord.mockResolvedValue({ id: 9, name: 'Updated task', display_name: 'Updated task' })

    const fieldsByName = new Map<string, FieldMeta>([
      [
        'task_ids',
        field('task_ids', {
          type: 'one2many',
          related_model: 'project.task',
        }),
      ],
    ])

    await saveNestedX2ManyRecords(
      {
        task_ids: {
          ids: [9],
          count: 1,
          records: [{ id: 9, display_name: 'Updated task', name: 'Updated task' }],
        },
      },
      {
        task_ids: {
          ids: [9],
          count: 1,
          records: [{ id: 9, display_name: 'Old task', name: 'Old task' }],
        },
      },
      fieldsByName,
      ['task_ids'],
      { parentModelName: 'project.project', parentRecordId: 5 },
    )

    expect(patchModelRecord).toHaveBeenCalledWith('project.task', 9, { name: 'Updated task' })
    expect(createModelRecord).not.toHaveBeenCalled()
  })

  it('creates draft one2many rows with inverse field set', async () => {
    fetchModelFields.mockResolvedValue([
      {
        name: 'name',
        type: 'char',
        string: 'Name',
        required: true,
        readonly: false,
        store: true,
        related_model: null,
        selection: null,
      },
      {
        name: 'project_id',
        type: 'many2one',
        string: 'Project',
        required: false,
        readonly: false,
        store: true,
        related_model: 'project.project',
        selection: null,
      },
    ])

    createModelRecord.mockResolvedValue({
      id: 42,
      name: 'Draft task',
      display_name: 'Draft task',
      project_id: 5,
    })

    const fieldsByName = new Map<string, FieldMeta>([
      [
        'task_ids',
        field('task_ids', {
          type: 'one2many',
          related_model: 'project.task',
        }),
      ],
    ])

    const result = await saveNestedX2ManyRecords(
      {
        task_ids: {
          ids: [],
          count: 1,
          records: [{ id: -1, name: 'Draft task', display_name: 'Draft task' }],
        },
      },
      { task_ids: { ids: [], count: 0, records: [] } },
      fieldsByName,
      ['task_ids'],
      { parentModelName: 'project.project', parentRecordId: 5 },
    )

    expect(createModelRecord).toHaveBeenCalledWith('project.task', {
      name: 'Draft task',
      project_id: 5,
    })
    expect(patchModelRecord).not.toHaveBeenCalled()
    expect(result.task_ids).toMatchObject({
      ids: [42],
      count: 1,
    })
  })
})
