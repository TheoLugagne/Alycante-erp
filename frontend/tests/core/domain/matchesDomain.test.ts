import { describe, expect, it } from 'vitest'
import { matchesDomain } from '@/core/domain/matchesDomain'

describe('matchesDomain', () => {
  const record = {
    id: 1,
    name: 'Task A',
    project_id: null,
    status: 'todo',
    priority: 2,
  }

  it('matches all records when domain is empty', () => {
    expect(matchesDomain(record, [])).toBe(true)
    expect(matchesDomain(record, undefined)).toBe(true)
  })

  it('matches equality with empty relational values', () => {
    expect(matchesDomain(record, [['project_id', '=', false]])).toBe(true)
    expect(matchesDomain(record, [['project_id', '=', '']])).toBe(true)
    expect(matchesDomain(record, [['project_id', '=', null]])).toBe(true)
    expect(matchesDomain(record, [['project_id', '=', 3]])).toBe(false)
  })

  it('matches inequality', () => {
    expect(matchesDomain(record, [['project_id', '!=', 3]])).toBe(true)
    expect(matchesDomain(record, [['project_id', '!=', false]])).toBe(false)
  })

  it('matches in operator', () => {
    expect(matchesDomain(record, [['status', 'in', ['todo', 'done']]])).toBe(true)
    expect(matchesDomain(record, [['status', 'in', ['done']]])).toBe(false)
  })

  it('matches ordered comparisons', () => {
    expect(matchesDomain(record, [['priority', '>=', 2]])).toBe(true)
    expect(matchesDomain(record, [['priority', '<', 2]])).toBe(false)
  })

  it('matches like and ilike operators', () => {
    expect(matchesDomain(record, [['name', 'like', 'Task']])).toBe(true)
    expect(matchesDomain(record, [['name', 'ilike', 'task a']])).toBe(true)
    expect(matchesDomain(record, [['name', 'like', 'missing']])).toBe(false)
  })

  it('matches relational refs on record values', () => {
    const linked = { ...record, project_id: { id: 5, display_name: 'Project' } }
    expect(matchesDomain(linked, [['project_id', '=', 5]])).toBe(true)
    expect(matchesDomain(linked, [['project_id', '=', false]])).toBe(false)
  })

  it('resolves context refs in domain expected values', () => {
    const linked = { ...record, project_id: 7 }
    expect(
      matchesDomain(linked, [['project_id', '=', { ref: 'id' }]], { id: 7 }),
    ).toBe(true)
    expect(
      matchesDomain(linked, [['project_id', '=', { ref: 'id' }]], { id: 3 }),
    ).toBe(false)
  })

  it('combines multiple terms with implicit AND', () => {
    expect(
      matchesDomain(record, [
        ['status', '=', 'todo'],
        ['project_id', '=', false],
      ]),
    ).toBe(true)
    expect(
      matchesDomain(record, [
        ['status', '=', 'todo'],
        ['project_id', '=', 3],
      ]),
    ).toBe(false)
  })
})
