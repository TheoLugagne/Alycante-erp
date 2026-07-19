import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import { setAcceptLanguage } from './localeHeader'
import enCommon from './locales/en/common.json'
import frCommon from './locales/fr/common.json'

export const SUPPORTED_LOCALES = ['en', 'fr'] as const
export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number]

const LOCALE_STORAGE_KEY = 'alycante.locale'

export interface BootstrapPayload {
  default_language: string
  application_name: string
}

function normalizeLocale(code: string | null | undefined): SupportedLocale | null {
  return normalizeLocaleCode(code)
}

export function normalizeLocaleCode(code: string | null | undefined): SupportedLocale | null {
  if (!code) {
    return null
  }
  const primary = code.replace('_', '-').split('-')[0]?.toLowerCase()
  if (primary && SUPPORTED_LOCALES.includes(primary as SupportedLocale)) {
    return primary as SupportedLocale
  }
  return null
}

export function resolveLocale(
  bootstrapLanguage: string | null | undefined,
): SupportedLocale {
  const stored = normalizeLocale(localStorage.getItem(LOCALE_STORAGE_KEY))
  if (stored) {
    return stored
  }

  const configured = normalizeLocale(bootstrapLanguage)
  if (configured) {
    return configured
  }

  const browser = normalizeLocale(navigator.language)
  if (browser) {
    return browser
  }

  return 'en'
}

export function getActiveLocale(): SupportedLocale {
  return normalizeLocale(i18n.language) ?? 'en'
}

export function setActiveLocale(locale: SupportedLocale): void {
  applyInstanceLocale(locale)
}

export function applyInstanceLocale(locale: SupportedLocale): void {
  localStorage.setItem(LOCALE_STORAGE_KEY, locale)
  setAcceptLanguage(locale)
  void i18n.changeLanguage(locale)
}

async function fetchBootstrap(): Promise<BootstrapPayload> {
  return fetch('/api/bootstrap/', { credentials: 'same-origin' }).then(async (response) => {
    if (!response.ok) {
      throw new Error(`${response.status} ${response.statusText}`)
    }
    return (await response.json()) as BootstrapPayload
  })
}

let initPromise: Promise<BootstrapPayload> | null = null

export function initI18n(): Promise<BootstrapPayload> {
  if (!initPromise) {
    initPromise = (async () => {
      const bootstrap = await fetchBootstrap()
      const locale = resolveLocale(bootstrap.default_language)

      await i18n.use(initReactI18next).init({
        lng: locale,
        fallbackLng: 'en',
        supportedLngs: [...SUPPORTED_LOCALES],
        resources: {
          en: { common: enCommon },
          fr: { common: frCommon },
        },
        defaultNS: 'common',
        ns: ['common'],
        interpolation: {
          escapeValue: false,
        },
      })
      setAcceptLanguage(locale)
      i18n.on('languageChanged', (nextLocale) => {
        setAcceptLanguage(normalizeLocale(nextLocale) ?? 'en')
      })

      return bootstrap
    })()
  }

  return initPromise
}

export function localeAcceptLanguage(): string {
  return getActiveLocale()
}

export default i18n
