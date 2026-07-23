import { createElement, type ComponentProps } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { Many2OneField } from '@/core/fields/Many2One'
import type { FieldMeta } from '@/core/fields/types'

function many2oneField(overrides: Partial<FieldMeta> = {}): FieldMeta {
  return {
    name: 'status_id',
    type: 'many2one',
    string: 'Status',
    required: false,
    readonly: false,
    store: true,
    related_model: 'project.status',
    selection: null,
    ...overrides,
  }
}

vi.mock('@/core/ModelFormPage', () => ({
  useOptionalModelFormContext: () => null,
}))

vi.mock('@/core/PagePathsContext', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/PagePathsContext')>()
  return {
    ...actual,
    useDetailPathForModel: () => '/project/statuses/:id',
  }
})

vi.mock('@/core/search/Search', () => ({
  Search: () => createElement('div', { 'data-testid': 'search-modal' }),
}))

function renderField(props: Partial<ComponentProps<typeof Many2OneField>> = {}) {
  const element = createElement(Many2OneField, {
    field: many2oneField(),
    value: { id: 3, display_name: 'In progress' },
    mode: 'edit',
    onChange: vi.fn(),
    ...props,
  })

  return renderToStaticMarkup(createElement(MemoryRouter, null, element))
}

describe('Many2OneField', () => {
  it('renders a relational picker in edit mode', () => {
    const markup = renderField()

    expect(markup).toContain('field-relational-picker')
    expect(markup).toContain('field-relational-picker__trigger')
    expect(markup).toContain('In progress')
    expect(markup).toContain('field-relational-picker__clear')
  })

  it('shows placeholder when empty and hides clear for required fields', () => {
    const markup = renderField({
      value: null,
      field: many2oneField({ required: true }),
    })

    expect(markup).toContain('field-relational-picker__placeholder')
    expect(markup).not.toContain('field-relational-picker__clear')
  })

  it('renders a link in detail mode', () => {
    const markup = renderField({ mode: 'detail' })

    expect(markup).toContain('field-relational-link')
    expect(markup).toContain('In progress')
    expect(markup).not.toContain('field-relational-picker')
  })
})
