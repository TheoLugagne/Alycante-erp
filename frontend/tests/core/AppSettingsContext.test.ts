import { beforeEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/i18n'
import { applyInstanceLocale, normalizeLocaleCode } from '@/i18n'

vi.mock('@/core/api', () => ({
  clearModelFieldsCache: vi.fn(),
}))

describe('normalizeLocaleCode', () => {
  it('maps supported language codes', () => {
    expect(normalizeLocaleCode('en')).toBe('en')
    expect(normalizeLocaleCode('fr')).toBe('fr')
    expect(normalizeLocaleCode('fr-FR')).toBe('fr')
  })

  it('returns null for unsupported codes', () => {
    expect(normalizeLocaleCode('de')).toBeNull()
  })
})

describe('applyInstanceLocale', () => {
  beforeEach(() => {
    vi.stubGlobal('localStorage', {
      getItem: vi.fn(),
      setItem: vi.fn(),
      removeItem: vi.fn(),
      clear: vi.fn(),
      length: 0,
      key: vi.fn(),
    })
  })

  it('activates i18next locale', async () => {
    applyInstanceLocale('fr')
    await i18n.changeLanguage('fr')
    expect(i18n.language).toBe('fr')
    applyInstanceLocale('en')
    await i18n.changeLanguage('en')
  })
})
