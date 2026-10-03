import { describe, expect, it } from 'vitest'
import {
  appendDomainParam,
  appendQuickSearch,
  conditionsFromDomain,
  domainFromSearchParam,
  parseDomainText,
  rowsToDomain,
  storedConditionValue,
} from '@/core/search/domain'

const searchConfig = { name: 'ilike', priority: '=', assignee_id: '=' }

describe('parseDomainText', () => {
  it('treats blank text as an empty domain', () => {
    expect(parseDomainText('   ', searchConfig)).toEqual({ ok: true, domain: [] })
  })

  it('accepts a JSON list of allowed triples', () => {
    expect(parseDomainText('[["name","ilike","acme"],["priority","=","1"]]', searchConfig)).toEqual({
      ok: true,
      domain: [
        ['name', 'ilike', 'acme'],
        ['priority', '=', '1'],
      ],
    })
  })

  it('stores many2one objects as ids', () => {
    const parsed = parseDomainText('[["assignee_id","=",{"id":4,"display_name":"Ada"}]]', searchConfig)
    expect(parsed).toEqual({
      ok: true,
      domain: [['assignee_id', '=', 4]],
    })
  })

  it('rejects invalid JSON, non-lists, and incomplete combinators', () => {
    expect(parseDomainText('{', searchConfig).ok).toBe(false)
    expect(parseDomainText('{"name":"acme"}', searchConfig)).toMatchObject({ error: 'not_list' })
    expect(parseDomainText('["|",["name","ilike","a"]]', searchConfig)).toMatchObject({
      error: 'invalid_domain',
    })
  })

  it('accepts another operator and an OR domain on searchable fields', () => {
    expect(parseDomainText('[["name","=","acme"]]', searchConfig)).toEqual({
      ok: true,
      domain: [['name', '=', 'acme']],
    })
    expect(
      parseDomainText('["|",["name","ilike","a"],["priority","=","1"]]', searchConfig),
    ).toEqual({
      ok: true,
      domain: ['|', ['name', 'ilike', 'a'], ['priority', '=', '1']],
    })
  })

  it('rejects fields and operators outside the list search map', () => {
    expect(parseDomainText('[["description","ilike","a"]]', searchConfig)).toMatchObject({
      error: 'unknown_field',
      field: 'description',
    })
    expect(parseDomainText('[["name","child_of","acme"]]', searchConfig)).toMatchObject({
      error: 'operator_mismatch',
      field: 'name',
      operator: 'child_of',
    })
  })
})

describe('domainFromSearchParam', () => {
  it('returns an empty domain when the param is missing or not allowed', () => {
    expect(domainFromSearchParam(null, searchConfig)).toEqual([])
    expect(domainFromSearchParam('[["description","ilike","a"]]', searchConfig)).toEqual([])
    expect(domainFromSearchParam('[["name","ilike","acme"]]', undefined)).toEqual([])
  })
})

describe('appendDomainParam', () => {
  it('leaves the route unchanged when the domain is empty', () => {
    expect(appendDomainParam('/api/project/tasks/?fields=name', [])).toBe(
      '/api/project/tasks/?fields=name',
    )
  })

  it('adds the domain beside existing query params', () => {
    const url = appendDomainParam('/api/project/tasks/?fields=name', [['name', 'ilike', 'acme']])
    const params = new URL(url, 'http://localhost').searchParams
    expect(params.get('fields')).toBe('name')
    expect(JSON.parse(params.get('domain') ?? '')).toEqual([['name', 'ilike', 'acme']])
  })
})

describe('appendQuickSearch', () => {
  it('adds the query on the first text field and keeps earlier conditions', () => {
    expect(appendQuickSearch([['priority', '=', '1']], searchConfig, '  acme ')).toEqual([
      ['priority', '=', '1'],
      ['name', 'ilike', 'acme'],
    ])
  })

  it('ignores a blank query', () => {
    expect(appendQuickSearch([], searchConfig, '   ')).toBeNull()
  })

  it('uses the first field when the list has no text search', () => {
    expect(appendQuickSearch([], { status_id: '=' }, 'open')).toEqual([['status_id', '=', 'open']])
  })

  it('ands a quick search onto an OR domain', () => {
    expect(
      appendQuickSearch(
        ['|', ['name', 'ilike', 'a'], ['priority', '=', '1']],
        searchConfig,
        'b',
      ),
    ).toEqual(['&', '|', ['name', 'ilike', 'a'], ['priority', '=', '1'], ['name', 'ilike', 'b']])
  })
})

describe('rowsToDomain', () => {
  it('keeps an all-AND list and emits prefix notation when a link is OR', () => {
    expect(
      rowsToDomain(
        [
          { field: 'name', operator: 'ilike', value: 'a' },
          { field: 'priority', operator: '=', connector: '&', value: '1' },
        ],
        searchConfig,
      ),
    ).toEqual([
      ['name', 'ilike', 'a'],
      ['priority', '=', '1'],
    ])
    expect(
      rowsToDomain(
        [
          { field: 'name', operator: 'ilike', value: 'a' },
          { field: 'priority', operator: '=', connector: '|', value: '1' },
        ],
        searchConfig,
      ),
    ).toEqual(['|', ['name', 'ilike', 'a'], ['priority', '=', '1']])
    expect(
      conditionsFromDomain(['|', ['name', 'ilike', 'a'], ['priority', '=', '1']]),
    ).toEqual([
      { field: 'name', operator: 'ilike', connector: '&', value: 'a' },
      { field: 'priority', operator: '=', connector: '|', value: '1' },
    ])
  })

  it('drops empty values and keeps false and zero', () => {
    expect(storedConditionValue({ id: 8, display_name: 'Ada' })).toBe(8)
    expect(
      rowsToDomain(
        [
          { field: 'name', value: '' },
          { field: 'priority', value: 0 },
          { field: 'assignee_id', value: { id: 8, display_name: 'Ada' } },
        ],
        searchConfig,
      ),
    ).toEqual([
      ['priority', '=', 0],
      ['assignee_id', '=', 8],
    ])
  })
})
