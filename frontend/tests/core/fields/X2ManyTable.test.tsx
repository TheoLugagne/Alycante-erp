import { createElement, type ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { X2ManyRecordsTable } from '@/core/fields/relational/X2ManyRecordsTable'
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

describe('X2ManyRecordsTable', () => {
  it('renders comodel columns and values', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['perm_read', field('perm_read', { type: 'boolean', string: 'Read' })],
      ['perm_write', field('perm_write', { type: 'boolean', string: 'Write' })],
    ])

    const markup = renderToStaticMarkup(
      createElement(X2ManyRecordsTable, {
        rows: [{ id: 1, perm_read: true, perm_write: false }],
        columns: ['perm_read', 'perm_write'],
        fieldsByName,
        mode: 'detail',
      }),
    )

    expect(markup).toContain('field-x2many-table')
    expect(markup).toContain('Read')
    expect(markup).toContain('Write')
    expect(markup).toContain('field-boolean--true')
    expect(markup).toContain('field-boolean--false')
  })

  it('renders editable inputs and remove actions in edit mode', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['name', field('name', { string: 'Name' })],
    ])

    const markup = renderToStaticMarkup(
      createElement(X2ManyRecordsTable, {
        rows: [{ id: -1, name: '' }],
        columns: ['name'],
        fieldsByName,
        mode: 'edit',
        onCellChange: vi.fn(),
        onRemove: vi.fn(),
      }),
    )

    expect(markup).toContain('New')
    expect(markup).toContain('field-input')
    expect(markup).toContain('field-x2many-table__remove')
  })

  it('renders remove actions in detail mode when onRemove is provided', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['name', field('name', { string: 'Name' })],
    ])

    const markup = renderToStaticMarkup(
      createElement(X2ManyRecordsTable, {
        rows: [{ id: 1, name: 'Alice' }],
        columns: ['name'],
        fieldsByName,
        mode: 'detail',
        onRemove: vi.fn(),
      }),
    )

    expect(markup).not.toContain('field-input')
    expect(markup).toContain('field-x2many-table__remove')
  })

  it('links a saved row id to the form and leaves new rows as text', () => {
    const fieldsByName = new Map<string, FieldMeta>([
      ['name', field('name', { string: 'Name' })],
    ])

    function render(element: ReactElement) {
      return renderToStaticMarkup(createElement(MemoryRouter, null, element))
    }

    const saved = render(
      createElement(X2ManyRecordsTable, {
        rows: [{ id: 7, name: 'Ada' }],
        columns: ['name'],
        fieldsByName,
        mode: 'detail',
        detailPath: '/project/tasks/:id',
      }),
    )
    const draft = render(
      createElement(X2ManyRecordsTable, {
        rows: [{ id: -1, name: '' }],
        columns: ['name'],
        fieldsByName,
        mode: 'edit',
        detailPath: '/project/tasks/:id',
        onCellChange: vi.fn(),
      }),
    )

    expect(saved).toContain('href="/project/tasks/7"')
    expect(saved).toContain('Open record 7')
    expect(draft).toContain('New')
    expect(draft).not.toContain('href="/project/tasks/-1"')
  })
})
