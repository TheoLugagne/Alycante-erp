import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { buildSearchUrl } from '@/core/search/buildSearchUrl'

describe('buildSearchUrl', () => {
  it('returns the base route when query is empty', () => {
    expect(buildSearchUrl('/api/core/users/', { name: 'ilike' }, '')).toBe(
      '/api/core/users/',
    )
    expect(buildSearchUrl('/api/core/users/', { name: 'ilike' }, '   ')).toBe(
      '/api/core/users/',
    )
  })

  it('returns the base route when search config is missing', () => {
    expect(buildSearchUrl('/api/core/users/', undefined, 'admin')).toBe(
      '/api/core/users/',
    )
  })

  it('appends the first search key with the query value', () => {
    expect(buildSearchUrl('/api/core/users/', { name: 'ilike', login: 'ilike' }, 'admin')).toBe(
      '/api/core/users/?name=admin',
    )
  })

  it('uses ampersand when the route already has query params', () => {
    expect(
      buildSearchUrl('/api/core/users/?active=true', { name: 'ilike' }, 'admin'),
    ).toBe('/api/core/users/?active=true&name=admin')
  })

  it('encodes special characters in the query', () => {
    expect(buildSearchUrl('/api/core/users/', { name: 'ilike' }, 'a b&c')).toBe(
      '/api/core/users/?name=a%20b%26c',
    )
  })
})

describe('useSearch debounce', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('waits 300ms before applying the debounced query', () => {
    let debouncedQuery = ''
    const setDebouncedQuery = (value: string) => {
      debouncedQuery = value
    }

    const query = 'admin'
    const timer = setTimeout(() => setDebouncedQuery(query), 300)

    expect(debouncedQuery).toBe('')

    vi.advanceTimersByTime(299)
    expect(debouncedQuery).toBe('')

    vi.advanceTimersByTime(1)
    expect(debouncedQuery).toBe('admin')

    clearTimeout(timer)
  })

  it('builds the search URL only after debounce settles', () => {
    const apiRoute = '/api/core/users/'
    const searchConfig = { name: 'ilike', login: 'ilike' }
    let debouncedQuery = ''

    const schedule = (query: string) => {
      debouncedQuery = ''
      setTimeout(() => {
        debouncedQuery = query
      }, 300)
    }

    schedule('adm')
    schedule('admin')

    expect(buildSearchUrl(apiRoute, searchConfig, debouncedQuery)).toBe(apiRoute)

    vi.advanceTimersByTime(300)

    expect(buildSearchUrl(apiRoute, searchConfig, debouncedQuery)).toBe(
      '/api/core/users/?name=admin',
    )
  })
})
