import { describe, expect, it } from 'vitest'
import type { FieldMeta } from '@/core/fields/types'
import {
  groupRecordsByField,
  kanbanColumnsFromField,
  kanbanDragPayload,
  normalizeGroupValue,
  parseKanbanDragPayload,
} from '@/core/kanbanUtils'
import { enrichPageDefinition } from '@/core/pageMeta'
import { detailApiRouteForPage } from '@/core/formValues'
import type { PageDefinition } from '@/core/types'

describe('kanbanUtils', () => {
  const statusField: FieldMeta = {
    name: 'status',
    type: 'selection',
    string: 'Status',
    required: false,
    readonly: false,
    store: true,
    related_model: null,
    selection: [
      { value: 'todo', label: 'To do' },
      { value: 'done', label: 'Done' },
    ],
  }

  it('builds columns from selection field and appends no-value column', () => {
    const columns = kanbanColumnsFromField(statusField, 'No value')
    expect(columns).toEqual([
      { value: 'todo', label: 'To do' },
      { value: 'done', label: 'Done' },
      { value: null, label: 'No value' },
    ])
  })

  it('groups records by field value including empty values', () => {
    const columns = kanbanColumnsFromField(statusField, 'No value')
    const groups = groupRecordsByField(
      [
        { id: 1, status: 'todo' },
        { id: 2, status: 'done' },
        { id: 3, status: null },
        { id: 4, status: '' },
      ],
      'status',
      columns,
    )

    expect(groups.get('todo')).toHaveLength(1)
    expect(groups.get('done')).toHaveLength(1)
    expect(groups.get(null)).toHaveLength(2)
  })

  it('normalizes empty group values to null', () => {
    expect(normalizeGroupValue(null)).toBeNull()
    expect(normalizeGroupValue('')).toBeNull()
    expect(normalizeGroupValue(false)).toBeNull()
    expect(normalizeGroupValue('todo')).toBe('todo')
  })

  it('serializes and parses drag payloads', () => {
    const payload = kanbanDragPayload(7, 'todo')
    expect(parseKanbanDragPayload(payload)).toEqual({
      recordId: 7,
      sourceValue: 'todo',
    })
  })
})

describe('pageMeta kanban routing', () => {
  it('enriches kanban page definitions with list api route', () => {
    const page = enrichPageDefinition(
      {
        id: 'project.task.kanban',
        type: 'kanban',
        model: 'project.task',
        path: '/project/tasks/kanban',
        kanban: {
          groupBy: 'status',
          titleField: 'name',
          cardFields: ['priority'],
        },
      },
      'project',
      'TaskKanban',
    )

    expect(page.api_route).toBe('/api/project/tasks/')
    expect(page.kanban?.groupBy).toBe('status')
  })
})

describe('detailApiRouteForPage', () => {
  it('derives detail route from api_prefix for kanban pages', () => {
    const page: PageDefinition = {
      page_id: 'project.task.kanban',
      addon: 'project',
      type: 'kanban',
      path: '/project/tasks/kanban',
      model: 'project.task',
      api_prefix: 'project/tasks',
      api_route: '/api/project/tasks/',
    }

    expect(detailApiRouteForPage(page)).toBe('/api/project/tasks/<id>/')
  })
})
