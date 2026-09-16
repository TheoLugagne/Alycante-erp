// @vitest-environment jsdom

import { afterEach, describe, expect, it, vi } from 'vitest'
import { reloadApp, restorePathFromReloadHash } from '@/core/reloadApp'

afterEach(() => {
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

describe('reloadApp', () => {
  it('reloads when the current path is the site root', () => {
    window.history.replaceState(null, '', '/')
    const reload = vi.fn()
    vi.stubGlobal('location', {
      pathname: '/',
      search: '',
      hash: '',
      reload,
      replace: vi.fn(),
    })

    reloadApp()

    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('bounces deep routes through /#/path so Apache can serve index.html', () => {
    const replace = vi.fn()
    vi.stubGlobal('location', {
      pathname: '/core/modules/workspace',
      search: '',
      hash: '',
      reload: vi.fn(),
      replace,
    })

    reloadApp()

    expect(replace).toHaveBeenCalledWith('/#/core/modules/workspace')
  })

  it('preserves the query string inside the hash bounce', () => {
    const replace = vi.fn()
    vi.stubGlobal('location', {
      pathname: '/workspace/workspaces/1/browse',
      search: '?page=12',
      hash: '',
      reload: vi.fn(),
      replace,
    })

    reloadApp()

    expect(replace).toHaveBeenCalledWith('/#/workspace/workspaces/1/browse?page=12')
  })
})

describe('restorePathFromReloadHash', () => {
  it('restores the client route from the bounce hash', () => {
    window.history.replaceState(null, '', '/#/core/modules/workspace')

    restorePathFromReloadHash()

    expect(window.location.pathname).toBe('/core/modules/workspace')
    expect(window.location.hash).toBe('')
  })

  it('is a no-op without a bounce hash', () => {
    window.history.replaceState(null, '', '/core/modules')

    restorePathFromReloadHash()

    expect(window.location.pathname).toBe('/core/modules')
  })
})
