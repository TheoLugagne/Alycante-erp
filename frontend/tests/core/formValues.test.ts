import { describe, expect, it } from 'vitest'
import type { FieldMeta } from '@/core/fields/types'
import type { PageDefinition } from '@/core/types'
import {
  applyFormUpdates,
  createPathForListPage,
  detailApiRouteForPage,
  detailPathForFormPage,
  fieldTriggersOnchange,
  isCreateFormPage,
  isFormChanged,
  listApiRouteForPage,
  listPathForFormPage,
  mergeNestedDomainContext,
  parseFieldErrorMessage,
  pickFormValues,
  savedRecordToRelationalRef,
  serializeOnchangePayload,
  serializeRecordPayload,
  unlinkApiRouteForPage,
  validateFormRecord,
} from '@/core/formValues'

function field(
  name: string,
  overrides: Partial<FieldMeta> = {},
): FieldMeta {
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

function fieldsMap(entries: [string, Partial<FieldMeta>][]): Map<string, FieldMeta> {
  return new Map(entries.map(([name, overrides]) => [name, field(name, overrides)]))
}

describe('validateFormRecord', () => {
  it('flags empty required fields', () => {
    const fieldsByName = fieldsMap([['name', { required: true, string: 'Name' }]])
    const errors = validateFormRecord({ name: '' }, ['name'], fieldsByName)

    expect(errors).toEqual({ name: 'Name is required.' })
  })

  it('skips readonly required fields', () => {
    const fieldsByName = fieldsMap([
      ['code', { required: true, readonly: true, string: 'Code' }],
    ])
    const errors = validateFormRecord({ code: '' }, ['code'], fieldsByName)

    expect(errors).toEqual({})
  })

  it('skips computed readonly required fields', () => {
    const fieldsByName = fieldsMap([
      ['amount', { required: true, readonly: true, compute: '_compute_amount', type: 'float' }],
    ])
    const errors = validateFormRecord({ amount: null }, ['amount'], fieldsByName)

    expect(errors).toEqual({})
  })

  it('allows empty password fields on edit', () => {
    const fieldsByName = fieldsMap([
      ['password', { required: true, password: true, string: 'Password' }],
    ])
    const errors = validateFormRecord({ password: '' }, ['password'], fieldsByName, {
      isCreate: false,
    })

    expect(errors).toEqual({})
  })

  it('requires password fields on create', () => {
    const fieldsByName = fieldsMap([
      ['password', { required: true, password: true, string: 'Password' }],
    ])
    const errors = validateFormRecord({ password: '' }, ['password'], fieldsByName, {
      isCreate: true,
    })

    expect(errors).toEqual({ password: 'Password is required.' })
  })

  it('validates relational and numeric required fields', () => {
    const fieldsByName = fieldsMap([
      ['partner_id', { required: true, type: 'many2one', string: 'Partner' }],
      ['quantity', { required: true, type: 'integer', string: 'Quantity' }],
    ])
    const errors = validateFormRecord(
      { partner_id: null, quantity: '' },
      ['partner_id', 'quantity'],
      fieldsByName,
    )

    expect(errors).toEqual({
      partner_id: 'Partner is required.',
      quantity: 'Quantity is required.',
    })
  })
})

describe('applyFormUpdates', () => {
  it('merges writable field updates', () => {
    const fieldsByName = fieldsMap([
      ['quantity', { type: 'integer' }],
      ['note', { type: 'text' }],
    ])

    const result = applyFormUpdates(
      { quantity: 1, note: 'old' },
      { quantity: 3, note: 'new' },
      fieldsByName,
    )

    expect(result).toEqual({
      values: { quantity: 3, note: 'new' },
    })
  })

  it('rejects readonly non-computed field changes from onchange', () => {
    const fieldsByName = fieldsMap([['code', { readonly: true }]])

    const result = applyFormUpdates({ code: 'A' }, { code: 'B' }, fieldsByName)

    expect(result).toEqual({
      error: {
        fieldName: 'code',
        message: "Cannot update readonly field 'code' via onchange.",
      },
    })
  })

  it('allows computed readonly field updates from onchange', () => {
    const fieldsByName = fieldsMap([
      ['quantity', { type: 'integer' }],
      ['amount', { readonly: true, compute: '_compute_amount', type: 'float' }],
    ])

    const result = applyFormUpdates(
      { quantity: 2, amount: 0 },
      { amount: 20 },
      fieldsByName,
    )

    expect(result).toEqual({
      values: { quantity: 2, amount: 20 },
    })
  })

  it('allows stored computed readonly updates from onchange', () => {
    const fieldsByName = fieldsMap([
      ['partner_id', { type: 'many2one' }],
      ['partner_label', { readonly: true, compute: '_compute_partner_label', store: true }],
    ])

    const result = applyFormUpdates(
      { partner_id: 10, partner_label: 'Acme' },
      { partner_label: 'Acme Corp' },
      fieldsByName,
    )

    expect(result).toEqual({
      values: { partner_id: 10, partner_label: 'Acme Corp' },
    })
  })

  it('allows no-op updates on readonly fields', () => {
    const fieldsByName = fieldsMap([['code', { readonly: true }]])

    const result = applyFormUpdates({ code: 'A' }, { code: 'A' }, fieldsByName)

    expect(result).toEqual({
      values: { code: 'A' },
    })
  })
})

describe('serializeRecordPayload', () => {
  it('omits readonly and computed fields from create/write payloads', () => {
    const fieldsByName = fieldsMap([
      ['quantity', { type: 'integer' }],
      ['code', { readonly: true }],
      ['amount', { readonly: true, compute: '_compute_amount', type: 'float' }],
      ['partner_label', { readonly: true, compute: '_compute_partner_label', store: true }],
    ])

    const payload = serializeRecordPayload(
      {
        quantity: 2,
        code: 'AUTO',
        amount: 20,
        partner_label: 'Acme',
      },
      ['quantity', 'code', 'amount', 'partner_label'],
      fieldsByName,
    )

    expect(payload).toEqual({ quantity: 2 })
  })

  it('serializes relational refs and numeric values', () => {
    const fieldsByName = fieldsMap([
      ['partner_id', { type: 'many2one' }],
      ['quantity', { type: 'integer' }],
      ['unit_price', { type: 'float' }],
      ['active', { type: 'boolean' }],
    ])

    const payload = serializeRecordPayload(
      {
        partner_id: { id: 7, display_name: 'Acme' },
        quantity: '4',
        unit_price: '12.5',
        active: true,
      },
      ['partner_id', 'quantity', 'unit_price', 'active'],
      fieldsByName,
    )

    expect(payload).toEqual({
      partner_id: 7,
      quantity: 4,
      unit_price: 12.5,
      active: true,
    })
  })

  it('serializes x2many fields as sorted id lists', () => {
    const fieldsByName = fieldsMap([
      ['line_ids', { type: 'one2many' }],
      ['tag_ids', { type: 'many2many' }],
    ])

    const payload = serializeRecordPayload(
      {
        line_ids: {
          ids: [3, 1, 2],
          count: 3,
          records: [
            { id: 3, display_name: 'Line C' },
            { id: 1, display_name: 'Line A' },
            { id: 2, display_name: 'Line B' },
          ],
        },
        tag_ids: { ids: [7], count: 1, records: [{ id: 7, display_name: 'Tag' }] },
      },
      ['line_ids', 'tag_ids'],
      fieldsByName,
    )

    expect(payload).toEqual({
      line_ids: [1, 2, 3],
      tag_ids: [7],
    })
  })
})

describe('fieldTriggersOnchange', () => {
  it('returns true when the field has an onchange handler', () => {
    expect(
      fieldTriggersOnchange('quantity', { onchange: ['quantity'], compute: [] }),
    ).toBe(true)
  })

  it('returns true when the field triggers compute recomputation', () => {
    expect(
      fieldTriggersOnchange('partner_id', { onchange: [], compute: ['partner_id'] }),
    ).toBe(true)
  })

  it('returns false when the field has neither onchange nor compute triggers', () => {
    expect(
      fieldTriggersOnchange('name', { onchange: ['quantity'], compute: ['partner_id'] }),
    ).toBe(false)
  })
})

describe('serializeOnchangePayload', () => {
  it('includes computed fields for onchange requests', () => {
    const fieldsByName = fieldsMap([
      ['quantity', { type: 'integer' }],
      ['amount', { readonly: true, compute: '_compute_amount', type: 'float' }],
    ])

    const payload = serializeOnchangePayload(
      { quantity: 3, amount: 0 },
      ['quantity', 'amount'],
      fieldsByName,
    )

    expect(payload).toEqual({ quantity: 3, amount: 0 })
  })

  it('skips x2many fields from onchange payloads', () => {
    const fieldsByName = fieldsMap([
      ['name', {}],
      ['line_ids', { type: 'one2many' }],
      ['tag_ids', { type: 'many2many' }],
    ])

    const payload = serializeOnchangePayload(
      {
        name: 'Order',
        line_ids: { ids: [1, 2], count: 2 },
        tag_ids: { ids: [3], count: 1 },
      },
      ['name', 'line_ids', 'tag_ids'],
      fieldsByName,
    )

    expect(payload).toEqual({ name: 'Order' })
  })
})

describe('isFormChanged', () => {
  it('returns false when draft matches the loaded record', () => {
    const fieldsByName = fieldsMap([
      ['name', {}],
      ['content_markdown', {}],
    ])
    const columns = ['name', 'content_markdown']
    const source = { id: 1, name: 'Home', content_markdown: 'Hello' }

    expect(
      isFormChanged(
        { name: 'Home', content_markdown: 'Hello' },
        source,
        columns,
        columns,
        fieldsByName,
        false,
      ),
    ).toBe(false)
  })

  it('returns true when draft differs from the loaded record', () => {
    const fieldsByName = fieldsMap([
      ['name', {}],
      ['content_markdown', {}],
    ])
    const columns = ['name', 'content_markdown']
    const source = { id: 1, name: 'Home', content_markdown: 'Hello' }

    expect(
      isFormChanged(
        { name: 'Home', content_markdown: 'Hello world' },
        source,
        columns,
        columns,
        fieldsByName,
        false,
      ),
    ).toBe(true)
  })

  it('returns true when a nested one2many row is edited without changing ids', () => {
    const fieldsByName = fieldsMap([
      ['name', {}],
      ['task_ids', { type: 'one2many', related_model: 'project.task' }],
    ])
    const columns = ['name', 'task_ids']
    const source = {
      id: 5,
      name: 'Project',
      task_ids: {
        ids: [9],
        count: 1,
        records: [{ id: 9, name: 'Old task' }],
      },
    }

    expect(
      isFormChanged(
        {
          name: 'Project',
          task_ids: {
            ids: [9],
            count: 1,
            records: [{ id: 9, name: 'Updated task' }],
          },
        },
        source,
        columns,
        columns,
        fieldsByName,
        false,
      ),
    ).toBe(true)
  })

  it('returns true when a nested one2many draft row is added', () => {
    const fieldsByName = fieldsMap([
      ['name', {}],
      ['task_ids', { type: 'one2many', related_model: 'project.task' }],
    ])
    const columns = ['name', 'task_ids']
    const source = {
      id: 5,
      name: 'Project',
      task_ids: { ids: [], count: 0, records: [] },
    }

    expect(
      isFormChanged(
        {
          name: 'Project',
          task_ids: {
            ids: [],
            count: 1,
            records: [{ id: -1, name: 'Draft task' }],
          },
        },
        source,
        columns,
        columns,
        fieldsByName,
        false,
      ),
    ).toBe(true)
  })

  it('returns true when nested one2many row many2many links change', () => {
    const fieldsByName = fieldsMap([
      ['name', {}],
      ['task_ids', { type: 'one2many', related_model: 'project.task' }],
    ])
    const columns = ['name', 'task_ids']
    const source = {
      id: 5,
      name: 'Project',
      task_ids: {
        ids: [9],
        count: 1,
        records: [{ id: 9, name: 'Task', tag_ids: { ids: [1], count: 1 } }],
      },
    }

    expect(
      isFormChanged(
        {
          name: 'Project',
          task_ids: {
            ids: [9],
            count: 1,
            records: [{ id: 9, name: 'Task', tag_ids: { ids: [1, 2], count: 2 } }],
          },
        },
        source,
        columns,
        columns,
        fieldsByName,
        false,
      ),
    ).toBe(true)
  })
})

describe('parseFieldErrorMessage', () => {
  it('maps readonly onchange errors to field names', () => {
    const fieldsByName = fieldsMap([['code', { readonly: true }]])

    expect(
      parseFieldErrorMessage("Cannot update readonly field 'code' via onchange.", fieldsByName),
    ).toEqual({
      fieldName: 'code',
      message: "Cannot update readonly field 'code' via onchange.",
    })
  })

  it('maps required field errors by label', () => {
    const fieldsByName = fieldsMap([['name', { required: true, string: 'Display Name' }]])

    expect(parseFieldErrorMessage('Display Name is required.', fieldsByName)).toEqual({
      fieldName: 'name',
      message: 'Display Name is required.',
    })
  })
})

describe('mergeNestedDomainContext', () => {
  it('injects the parent inverse many2one when the nested row omits it', () => {
    expect(
      mergeNestedDomainContext(
        { id: 5, name: 'Website', tag_ids: { ids: [1], count: 1 } },
        { id: 9, name: 'Task' },
        'project_id',
      ),
    ).toMatchObject({
      id: 9,
      name: 'Task',
      project_id: { id: 5, display_name: 'Website' },
    })
  })

  it('keeps an existing inverse value on the nested row', () => {
    expect(
      mergeNestedDomainContext(
        { id: 5, name: 'Website' },
        { id: 9, project_id: { id: 8, display_name: 'Other' } },
        'project_id',
      ).project_id,
    ).toEqual({ id: 8, display_name: 'Other' })
  })
})

describe('form page helpers', () => {
  it('derives list and detail paths from form routes', () => {
    expect(listPathForFormPage('/orders/new')).toBe('/orders')
    expect(listPathForFormPage('/orders/:id/edit')).toBe('/orders')
    expect(detailPathForFormPage('/orders/new')).toBe('/orders/:id')
    expect(isCreateFormPage('/orders/new', undefined)).toBe(true)
    expect(isCreateFormPage('/orders/42/edit', '42')).toBe(false)
  })

  it('resolves list API routes from page metadata', () => {
    expect(listApiRouteForPage('/api/orders/<id>/', undefined)).toBe('/api/orders/')
    expect(listApiRouteForPage(undefined, 'orders')).toBe('/api/orders/')
    expect(listApiRouteForPage(undefined, undefined)).toBeNull()
  })

  it('resolves unlink API routes from page metadata', () => {
    expect(unlinkApiRouteForPage('/api/orders/<id>/', undefined)).toBe('/api/orders/unlink/')
    expect(unlinkApiRouteForPage(undefined, 'demo/contacts')).toBe('/api/demo/contacts/unlink/')
    expect(unlinkApiRouteForPage(undefined, undefined)).toBeNull()
  })

  it('resolves detail API routes from page metadata', () => {
    const formPage: PageDefinition = {
      page_id: 'demo.contact.form',
      type: 'form',
      path: '/demo/contacts/:id',
      addon: 'demo',
      model: 'demo.contact',
      api_route: '/api/demo/contacts/<id>/',
    }
    expect(detailApiRouteForPage(formPage)).toBe('/api/demo/contacts/<id>/')

    expect(
      detailApiRouteForPage({
        ...formPage,
        api_route: undefined,
        api_prefix: 'demo/contacts',
      }),
    ).toBe('/api/demo/contacts/<id>/')

    expect(
      detailApiRouteForPage({
        ...formPage,
        api_route: undefined,
        api_prefix: undefined,
      }),
    ).toBeNull()
  })

  it('picks configured form values from a record', () => {
    expect(
      pickFormValues({ id: 1, name: 'Acme', amount: 12 }, ['name', 'amount']),
    ).toEqual({
      name: 'Acme',
      amount: 12,
    })
  })
})

describe('createPathForListPage', () => {
  const listPage: PageDefinition = {
    page_id: 'demo.contact.list',
    type: 'list',
    path: '/demo/contacts',
    addon: 'demo',
    model: 'demo.contact',
  }

  it('prefers the registry path when present', () => {
    expect(createPathForListPage(listPage, '/demo/contacts/new')).toBe('/demo/contacts/new')
  })

  it('defaults to listPath/new for model-bound list pages', () => {
    expect(createPathForListPage(listPage, undefined)).toBe('/demo/contacts/new')
  })

  it('returns undefined when the list page has no model', () => {
    expect(
      createPathForListPage({ ...listPage, model: undefined }, undefined),
    ).toBeUndefined()
  })
})

describe('savedRecordToRelationalRef', () => {
  const page: PageDefinition = {
    page_id: 'project.status.create',
    type: 'form',
    path: '/project/status/new',
    addon: 'project',
    model: 'project.status',
    fields: ['name'],
  }

  it('prefers display_name from the saved record', () => {
    expect(savedRecordToRelationalRef({ id: 3, display_name: 'Open' }, page)).toEqual({
      id: 3,
      display_name: 'Open',
    })
  })

  it('falls back to name and then field columns', () => {
    expect(savedRecordToRelationalRef({ id: 4, name: 'Closed' }, page)).toEqual({
      id: 4,
      display_name: 'Closed',
    })
    expect(savedRecordToRelationalRef({ id: 5, name: '  ' }, page)).toEqual({
      id: 5,
      display_name: '#5',
    })
  })
})
