// @vitest-environment jsdom

import { afterEach, describe, expect, it } from 'vitest'
import { applyTheme } from '@/core/theme'

describe('applyTheme', () => {
  afterEach(() => {
    delete document.documentElement.dataset.theme
    document.documentElement.style.colorScheme = ''
  })

  it('sets dark theme on the document element', () => {
    applyTheme(true)
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.style.colorScheme).toBe('dark')
  })

  it('sets light theme on the document element', () => {
    applyTheme(false)
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.style.colorScheme).toBe('light')
  })
})
