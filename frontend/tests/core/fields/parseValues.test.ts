import { describe, expect, it } from 'vitest'
import {
  isX2ManyValue,
  parseRelationalRef,
  parseX2ManyValue,
} from '@/core/fields/parseValues'

describe('parseRelationalRef', () => {
  it('parses objects with display_name', () => {
    expect(parseRelationalRef({ id: 3, display_name: 'Admin' })).toEqual({
      id: 3,
      display_name: 'Admin',
    })
  })

  it('falls back to id label when display_name is missing', () => {
    expect(parseRelationalRef({ id: 7 })).toEqual({
      id: 7,
      display_name: '#7',
    })
  })
})

describe('parseX2ManyValue', () => {
  it('returns empty value for null', () => {
    expect(parseX2ManyValue(null)).toEqual({ ids: [], count: 0 })
  })

  it('passes through records when present', () => {
    expect(
      parseX2ManyValue({
        ids: [1, 2],
        count: 2,
        records: [
          { id: 1, display_name: 'User A' },
          { id: 2, display_name: 'User B' },
        ],
      }),
    ).toEqual({
      ids: [1, 2],
      count: 2,
      records: [
        { id: 1, display_name: 'User A' },
        { id: 2, display_name: 'User B' },
      ],
    })
  })

  it('parses id arrays without records', () => {
    expect(parseX2ManyValue([3, 5])).toEqual({
      ids: [3, 5],
      count: 2,
    })
  })

  it('recognizes x2many payloads via isX2ManyValue', () => {
    const value = { ids: [1], count: 1, records: [{ id: 1, display_name: 'One' }] }

    expect(isX2ManyValue(value)).toBe(true)
    expect(parseX2ManyValue(value)?.records).toEqual([
      { id: 1, display_name: 'One' },
    ])
  })
})
