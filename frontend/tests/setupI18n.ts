import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import enCommon from '../src/i18n/locales/en/common.json'
import frCommon from '../src/i18n/locales/fr/common.json'

void i18n.use(initReactI18next).init({
  lng: 'en',
  fallbackLng: 'en',
  supportedLngs: ['en', 'fr'],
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

export default i18n
