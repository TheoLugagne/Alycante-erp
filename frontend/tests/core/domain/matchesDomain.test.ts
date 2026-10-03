import { describe, expect, it } from 'vitest'
import { matchesDomain } from '@/core/domain/matchesDomain'
import { mergeNestedDomainContext } from '@/core/formValues'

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

  it('matches OR and grouped AND domains', () => {
    expect(
      matchesDomain(record, ['|', ['name', 'ilike', 'missing'], ['status', '=', 'todo']]),
    ).toBe(true)
    expect(
      matchesDomain(record, ['|', ['name', 'ilike', 'missing'], ['status', '=', 'done']]),
    ).toBe(false)
    expect(
      matchesDomain(record, [
        '|',
        '&',
        ['name', 'ilike', 'Task'],
        ['status', '=', 'todo'],
        ['priority', '<', 0],
      ]),
    ).toBe(true)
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

  it('matches many2many membership against a context project', () => {
    const tag = {
      id: 1,
      name: 'Bug',
      project_ids: { ids: [7, 9], count: 2 },
    }
    expect(
      matchesDomain(tag, [['project_ids', '=', { ref: 'project_id' }]], {
        project_id: { id: 7, display_name: 'Project' },
      }),
    ).toBe(true)
    expect(
      matchesDomain(tag, [['project_ids', '=', { ref: 'project_id' }]], {
        project_id: 4,
      }),
    ).toBe(false)
    expect(
      matchesDomain(tag, [['project_ids', '=', { ref: 'project_id' }]], {
        project_id: null,
      }),
    ).toBe(false)
  })

  it('matches many2many id lists with = and in', () => {
    const tag = { id: 2, name: 'Feature', project_ids: [3, 8] }
    expect(matchesDomain(tag, [['project_ids', '=', 8]])).toBe(true)
    expect(matchesDomain(tag, [['project_ids', 'in', [1, 8]]])).toBe(true)
    expect(matchesDomain(tag, [['project_ids', 'in', [1, 2]]])).toBe(false)
    expect(matchesDomain(tag, [['project_ids', '!=', 4]])).toBe(true)
  })

  it('matches nested task tag domains using the parent project id', () => {
    const tag = {
      id: 1,
      name: 'Bug',
      project_ids: { ids: [5], count: 1 },
    }
    const context = mergeNestedDomainContext(
      { id: 5, name: 'Website' },
      { id: 9, name: 'Task' },
      'project_id',
    )
    expect(
      matchesDomain(tag, [['project_ids', '=', { ref: 'project_id' }]], context),
    ).toBe(true)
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
