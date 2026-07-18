import { describe, expect, it, vi } from 'vitest'
import { resolveX2ManyEditMode } from '@/core/fields/relational/resolveX2ManyEditMode'
import type { FieldMeta } from '@/core/fields/types'

function field(overrides: Partial<FieldMeta> = {}): FieldMeta {
  return {
    name: 'users',
    type: 'many2many',
    string: 'Users',
    required: false,
    readonly: false,
    store: true,
    related_model: 'core.user',
    selection: null,
    ...overrides,
  }
}

describe('resolveX2ManyEditMode', () => {
  const onChange = vi.fn()

  it('defaults to full in form edit context', () => {
    expect(resolveX2ManyEditMode(field(), 'edit', onChange)).toBe('full')
    expect(resolveX2ManyEditMode(field(), 'edit', onChange, {})).toBe('full')
  })

  it('honours explicit edit options', () => {
    expect(resolveX2ManyEditMode(field(), 'edit', onChange, { edit: 'link' })).toBe('link')
    expect(resolveX2ManyEditMode(field(), 'edit', onChange, { edit: 'full' })).toBe('full')
    expect(resolveX2ManyEditMode(field(), 'edit', onChange, { edit: 'readonly' })).toBe('readonly')
  })

  it('returns readonly when field is readonly', () => {
    expect(resolveX2ManyEditMode(field({ readonly: true }), 'edit', onChange)).toBe('readonly')
    expect(
      resolveX2ManyEditMode(field({ readonly: true }), 'edit', onChange, { edit: 'full' }),
    ).toBe('readonly')
  })

  it('returns readonly without onChange', () => {
    expect(resolveX2ManyEditMode(field(), 'edit')).toBe('readonly')
    expect(resolveX2ManyEditMode(field(), 'edit', undefined, { edit: 'full' })).toBe('readonly')
  })

  it('returns readonly outside edit mode', () => {
    expect(resolveX2ManyEditMode(field(), 'detail', onChange)).toBe('readonly')
    expect(resolveX2ManyEditMode(field(), 'list', onChange, { edit: 'full' })).toBe('readonly')
  })
})
