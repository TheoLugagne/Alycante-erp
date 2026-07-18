import { describe, expect, it } from 'vitest'
import { resolveX2ManyDisplayMode } from '@/core/fields/relational/resolveX2ManyDisplayMode'

describe('resolveX2ManyDisplayMode', () => {
  it('defaults to badges in list view for all x2many fields', () => {
    expect(resolveX2ManyDisplayMode('one2many', undefined, 'list')).toBe('badge')
    expect(resolveX2ManyDisplayMode('many2many', undefined, 'list')).toBe('badge')
  })

  it('uses table display in detail view by field type by default', () => {
    expect(resolveX2ManyDisplayMode('one2many', undefined, 'detail')).toBe('list')
    expect(resolveX2ManyDisplayMode('many2many', undefined, 'detail')).toBe('badge')
  })

  it('honours explicit widget overrides', () => {
    expect(resolveX2ManyDisplayMode('one2many', 'one2many_list', 'list')).toBe('list')
    expect(resolveX2ManyDisplayMode('many2many', 'many2many_badge', 'detail')).toBe('badge')
  })
})
