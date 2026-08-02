import { describe, expect, it } from 'vitest'
import { mergePickerRestoreDraft, mergeSavedFormRecord, pickerRestoreBaseline, applyPickerSelection, applyX2ManyRowFieldChange, resolveRelationalCreateInitialValues } from '@/core/formValues'
import type { FieldMeta } from '@/core/fields/types'

describe('mergePickerRestoreDraft', () => {
  it('merges a top-level many2one selection', () => {
    const draft = mergePickerRestoreDraft({
      parentFormDraft: { name: 'Project', status_id: null },
      pickerSelection: {
        fieldName: 'status_id',
        value: { id: 3, display_name: 'Open' },
      },
    })

    expect(draft.status_id).toEqual({ id: 3, display_name: 'Open' })
  })

  it('merges a nested x2many row many2one selection', () => {
    const draft = mergePickerRestoreDraft({
      parentFormDraft: {
        name: 'Project',
        task_ids: {
          ids: [],
          count: 1,
          records: [{ id: -1, name: 'Task draft', milestone_id: null }],
        },
      },
      pickerSelection: {
        fieldName: 'task_ids',
        nestedFieldName: 'milestone_id',
        x2ManyRecordId: -1,
        value: { id: 8, display_name: 'Sprint 1' },
      },
    })

    const taskIds = draft.task_ids as {
      records?: Array<{ id: number; milestone_id?: { id: number; display_name: string } | null }>
    }
    expect(taskIds.records?.[0]?.milestone_id).toEqual({ id: 8, display_name: 'Sprint 1' })
  })

  it('keeps picker selection out of the save baseline', () => {
    const restoreState = {
      parentFormDraft: {
        name: 'Project',
        task_ids: {
          ids: [],
          count: 1,
          records: [{ id: -1, name: 'Task draft', milestone_id: null }],
        },
      },
      pickerSelection: {
        fieldName: 'task_ids',
        nestedFieldName: 'milestone_id',
        x2ManyRecordId: -1,
        value: { id: 8, display_name: 'Sprint 1' },
      },
    }

    const baseline = pickerRestoreBaseline(restoreState)
    const working = mergePickerRestoreDraft(restoreState)

    const baselineTaskIds = baseline.task_ids as {
      records?: Array<{ milestone_id?: { id: number; display_name: string } | null }>
    }
    const workingTaskIds = working.task_ids as {
      records?: Array<{ milestone_id?: { id: number; display_name: string } | null }>
    }

    expect(baselineTaskIds.records?.[0]?.milestone_id).toBeNull()
    expect(workingTaskIds.records?.[0]?.milestone_id).toEqual({ id: 8, display_name: 'Sprint 1' })
  })

  it('applyPickerSelection updates nested x2many rows from current draft', () => {
    const next = applyPickerSelection(
      {
        task_ids: {
          ids: [],
          count: 1,
          records: [{ id: -1, name: 'Task draft', milestone_id: null }],
        },
      },
      {
        fieldName: 'task_ids',
        nestedFieldName: 'milestone_id',
        x2ManyRecordId: -1,
      },
      { id: 8, display_name: 'Sprint 1' },
    )

    const taskIds = next.task_ids as {
      records?: Array<{ milestone_id?: { id: number; display_name: string } | null }>
    }
    expect(taskIds.records?.[0]?.milestone_id).toEqual({ id: 8, display_name: 'Sprint 1' })
  })

  it('applyX2ManyRowFieldChange appends draft rows when missing from records', () => {
    const next = applyX2ManyRowFieldChange(
      {
        task_ids: { ids: [], count: 0 },
      },
      'task_ids',
      -1,
      'milestone_id',
      { id: 8, display_name: 'Sprint 1' },
    )

    const taskIds = next.task_ids as {
      records?: Array<{ id: number; milestone_id?: { id: number; display_name: string } }>
    }
    expect(taskIds.records?.[0]).toEqual({
      id: -1,
      milestone_id: { id: 8, display_name: 'Sprint 1' },
    })
  })
})

describe('resolveRelationalCreateInitialValues', () => {
  it('prefills milestone project_id from a project form', () => {
    expect(
      resolveRelationalCreateInitialValues('project.milestone', 'project.project', {
        id: 3,
        name: 'Website',
      }),
    ).toEqual({
      project_id: { id: 3, display_name: 'Website' },
    })
  })
})

describe('mergeSavedFormRecord', () => {
  it('preserves x2many row many2one values after parent save response', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      [
        'task_ids',
        {
          name: 'task_ids',
          type: 'one2many',
          string: 'Tasks',
          required: false,
          readonly: false,
          store: true,
          related_model: 'project.task',
          selection: null,
        },
      ],
    ])

    const merged = mergeSavedFormRecord(
      {
        id: 3,
        name: 'Project',
        task_ids: { ids: [42], count: 1 },
      },
      {
        id: 3,
        name: 'Project',
        task_ids: {
          ids: [42],
          count: 1,
          records: [
            {
              id: 42,
              name: 'Draft task',
              milestone_id: { id: 8, display_name: 'Sprint 1' },
            },
          ],
        },
      },
      ['name', 'task_ids'],
      fieldsByName,
    )

    const taskIds = merged.task_ids as {
      records?: Array<{ milestone_id?: { id: number; display_name: string } }>
    }
    expect(taskIds.records?.[0]?.milestone_id).toEqual({ id: 8, display_name: 'Sprint 1' })
  })
})
