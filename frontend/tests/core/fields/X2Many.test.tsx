import { createElement, type ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { X2ManyBadges } from '@/core/fields/relational/X2ManyBadges'
import { X2ManyRecordsList } from '@/core/fields/relational/X2ManyRecordsList'

const records = [
  { id: 1, display_name: 'Admin' },
  { id: 2, display_name: 'User' },
]

function renderWithRouter(element: ReactElement) {
  return renderToStaticMarkup(createElement(MemoryRouter, null, element))
}

describe('X2ManyRecordsList', () => {
  it('renders linked record names', () => {
    const markup = renderWithRouter(
      createElement(X2ManyRecordsList, {
        records,
        detailPath: '/core/users/:id',
      }),
    )

    expect(markup).toContain('field-x2many-list')
    expect(markup).toContain('Admin')
    expect(markup).toContain('User')
    expect(markup).toContain('/core/users/1')
  })

  it('renders plain labels without a detail path', () => {
    const markup = renderToStaticMarkup(
      createElement(X2ManyRecordsList, { records }),
    )

    expect(markup).toContain('field-x2many-list__label')
    expect(markup).not.toContain('field-x2many-list__link')
  })

  it('returns nothing when empty', () => {
    const markup = renderToStaticMarkup(
      createElement(X2ManyRecordsList, { records: [] }),
    )

    expect(markup).toBe('')
  })

  it('renders remove buttons in editable mode', () => {
    const onRemove = vi.fn()
    const markup = renderToStaticMarkup(
      createElement(X2ManyRecordsList, {
        records: [records[0]],
        readonly: false,
        onRemove,
      }),
    )

    expect(markup).toContain('field-x2many-list__remove')
    expect(markup).toContain('Remove Admin')
  })
})

describe('X2ManyBadges', () => {
  it('renders badge chips', () => {
    const markup = renderWithRouter(
      createElement(X2ManyBadges, {
        records,
        detailPath: '/core/users/:id',
        collapseToSingleRow: false,
      }),
    )

    expect(markup).toContain('field-x2many-badges-wrap')
    expect(markup).toContain('field-x2many-badges__chip')
    expect(markup).toContain('Admin')
    expect(markup).toContain('/core/users/2')
  })

  it('returns nothing when empty', () => {
    const markup = renderToStaticMarkup(
      createElement(X2ManyBadges, { records: [] }),
    )

    expect(markup).toBe('')
  })

  it('renders remove buttons in editable mode', () => {
    const markup = renderToStaticMarkup(
      createElement(X2ManyBadges, {
        records: [records[1]],
        readonly: false,
        onRemove: () => {},
        collapseToSingleRow: false,
      }),
    )

    expect(markup).toContain('field-x2many-badges__remove')
    expect(markup).toContain('Remove User')
  })

  it('wraps badges for single-row collapse layout', () => {
    const markup = renderToStaticMarkup(
      createElement(X2ManyBadges, { records }),
    )

    expect(markup).toContain('field-x2many-badges-wrap')
  })

  it('shows the first three records and a +N expand button', () => {
    const manyRecords = [
      { id: 1, display_name: 'One' },
      { id: 2, display_name: 'Two' },
      { id: 3, display_name: 'Three' },
      { id: 4, display_name: 'Four' },
      { id: 5, display_name: 'Five' },
    ]
    const markup = renderToStaticMarkup(
      createElement(X2ManyBadges, { records: manyRecords }),
    )

    expect(markup).toContain('One')
    expect(markup).toContain('Two')
    expect(markup).toContain('Three')
    expect(markup).not.toContain('Four')
    expect(markup).not.toContain('Five')
    expect(markup).toContain('field-x2many-badges__expand')
    expect(markup).toContain('+2')
  })
})
