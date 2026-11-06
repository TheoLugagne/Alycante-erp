import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { FieldValue } from '@/core/fields/FieldValue'
import type { FieldMeta } from '@/core/fields/types'

function charField(overrides: Partial<FieldMeta> = {}): FieldMeta {
  return {
    name: 'name',
    type: 'char',
    string: 'Name',
    required: false,
    readonly: false,
    store: true,
    related_model: null,
    selection: null,
    ...overrides,
  }
}

describe('FieldValue readonly behavior', () => {
  it('renders editable fields as inputs in edit mode', () => {
    const markup = renderToStaticMarkup(
      createElement(FieldValue, {
        field: charField(),
        value: 'Acme',
        mode: 'edit',
        onChange: () => {},
      }),
    )

    expect(markup).toContain('field-input')
    expect(markup).toContain('value="Acme"')
  })

  it('renders readonly fields as detail text in edit mode', () => {
    const markup = renderToStaticMarkup(
      createElement(FieldValue, {
        field: charField({ readonly: true }),
        value: 'AUTO',
        mode: 'edit',
      }),
    )

    expect(markup).not.toContain('field-input')
    expect(markup).toContain('field-char')
    expect(markup).toContain('AUTO')
  })

  it('renders computed readonly fields as detail text in edit mode', () => {
    const markup = renderToStaticMarkup(
      createElement(FieldValue, {
        field: charField({
          readonly: true,
          compute: '_compute_partner_label',
          store: true,
        }),
        value: 'Acme Corp',
        mode: 'edit',
      }),
    )

    expect(markup).not.toContain('field-input')
    expect(markup).toContain('Acme Corp')
  })

  it('renders selection list values with a data-selection class', () => {
    const markup = renderToStaticMarkup(
      createElement(FieldValue, {
        field: charField({
          name: 'kind',
          type: 'selection',
          string: 'Kind',
          selection: [
            { value: 'income', label: 'Income' },
            { value: 'expense', label: 'Expense' },
          ],
        }),
        value: 'income',
        mode: 'list',
      }),
    )

    expect(markup).toContain('data-selection="income"')
    expect(markup).toContain('field-selection--income')
    expect(markup).toContain('Income')
  })

  it('renders the budget_signed widget after budget widgets register', async () => {
    await import('@addons/budget/budgetUi')
    const markup = renderToStaticMarkup(
      createElement(FieldValue, {
        field: charField({
          name: 'signed_amount',
          type: 'float',
          string: 'Signed amount',
        }),
        value: 12.5,
        mode: 'list',
        widget: 'budget_signed',
      }),
    )

    expect(markup).toContain('budget-amount--income')
    expect(markup).toContain('+')
  })
})
