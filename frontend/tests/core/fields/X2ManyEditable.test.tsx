import { createElement, type ComponentProps } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { X2ManyEditable } from '@/core/fields/relational/X2ManyEditable'
import type { FieldMeta } from '@/core/fields/types'

const rows = [{ id: 1, name: 'Alice', display_name: 'Alice' }]
const badgeRecords = [
  { id: 1, display_name: 'Admin' },
  { id: 2, display_name: 'User' },
]

function x2manyField(overrides: Partial<FieldMeta> = {}): FieldMeta {
  return {
    name: 'model_access',
    type: 'one2many',
    string: 'Access rules',
    required: false,
    readonly: false,
    store: true,
    related_model: 'core.model_access',
    selection: null,
    ...overrides,
  }
}

function nameField(): FieldMeta {
  return {
    name: 'name',
    type: 'char',
    string: 'Name',
    required: false,
    readonly: false,
    store: true,
    related_model: null,
    selection: null,
  }
}

vi.mock('@/core/ModelContext', () => ({
  useModel: () => ({ id: 'core.group' }),
}))

vi.mock('@/core/PagePathsContext', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/PagePathsContext')>()
  return {
    ...actual,
    useDetailPathForModel: () => '/core/model_access/:id',
    useListPageForModel: () => ({ fields: ['name'], field_specs: undefined }),
  }
})

vi.mock('@/core/fields/useModelFields', () => ({
  useModelFields: () => ({
    fieldsByName: new Map([['name', nameField()]]),
    loading: false,
    error: null,
  }),
}))

vi.mock('@/core/fields/relational/useX2ManyRows', () => ({
  useX2ManyRows: () => ({
    rows,
    loading: false,
    error: null,
  }),
}))

vi.mock('@/core/fields/relational/useX2ManyRecords', () => ({
  useX2ManyRecords: () => ({
    records: badgeRecords,
    loading: false,
    error: null,
  }),
}))

const x2manyValue = {
  ids: [1],
  count: 1,
  records: rows,
}

function renderEditable(props: Partial<ComponentProps<typeof X2ManyEditable>> = {}) {
  const element = createElement(X2ManyEditable, {
    fieldType: 'one2many',
    field: x2manyField(),
    value: x2manyValue,
    onChange: vi.fn(),
    editMode: 'full',
    ...props,
  })

  return renderToStaticMarkup(createElement(MemoryRouter, null, element))
}

describe('X2ManyEditable', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('full mode', () => {
    it('renders editable inputs, remove actions, and both toolbar buttons for one2many', () => {
      const markup = renderEditable({ editMode: 'full', fieldType: 'one2many' })

      expect(markup).toContain('field-x2many-editable')
      expect(markup).toContain('field-input')
      expect(markup).toContain('field-x2many-table__remove')
      expect(markup).toContain('Add existing')
      expect(markup).toContain('Add row')
    })

    it('renders editable inputs for many2many without Add row', () => {
      const markup = renderEditable({
        editMode: 'full',
        fieldType: 'many2many',
        field: x2manyField({ type: 'many2many', name: 'users', related_model: 'core.user' }),
        widget: 'many2many_list',
      })

      expect(markup).toContain('field-input')
      expect(markup).toContain('Add existing')
      expect(markup).not.toContain('Add row')
    })
  })

  describe('link mode', () => {
    it('renders read-only table cells with remove and toolbar for one2many list', () => {
      const markup = renderEditable({
        editMode: 'link',
        fieldType: 'one2many',
        widget: 'one2many_list',
      })

      expect(markup).toContain('field-x2many-table')
      expect(markup).not.toContain('field-input')
      expect(markup).toContain('Alice')
      expect(markup).toContain('field-x2many-table__remove')
      expect(markup).toContain('Add existing')
      expect(markup).toContain('Add row')
    })

    it('renders badges with remove and toolbar without Add row for many2many', () => {
      const markup = renderEditable({
        editMode: 'link',
        fieldType: 'many2many',
        field: x2manyField({ type: 'many2many', name: 'users', related_model: 'core.user' }),
        widget: 'many2many_badge',
        value: {
          ids: [1, 2],
          count: 2,
          records: badgeRecords,
        },
      })

      expect(markup).toContain('field-x2many-badges')
      expect(markup).not.toContain('field-input')
      expect(markup).not.toContain('field-x2many-table')
      expect(markup).toContain('field-x2many-badges__remove')
      expect(markup).toContain('Add existing')
      expect(markup).not.toContain('Add row')
    })
  })
})
