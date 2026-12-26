import { useTranslation } from 'react-i18next'
import type { ViewPatch } from '@/core/viewInheritance'
import { ModelFormFields } from '@/core/ModelFormPage'

export const pageDefinition = {
  id: 'core.parameters.general',
  inherit: 'core.parameters',
  fields: [
    'application_name',
    'default_language',
    'maintenance_mode',
    'dark_mode',
    'allow_registration',
  ],
  sequence: 10,
} as const

export const viewPatches = [
  {
    target: "//nav[contains(@class,'parameters-nav')]",
    position: 'inside',
    sectionId: 'general',
    label: 'General',
    sequence: 10,
  },
  {
    target: "//div[contains(@class,'parameters-page__content')]",
    position: 'inside',
    sectionId: 'general',
  },
] as const satisfies readonly ViewPatch[]

const GENERAL_FIELDS = [
  'application_name',
  'default_language',
  'maintenance_mode',
  'dark_mode',
  'allow_registration',
] as const

export default function GeneralPanel() {
  const { t } = useTranslation()

  return (
    <div className="parameters-panel">
      <header className="parameters-panel__header">
        <h2 className="parameters-panel__title">{t('parameters.general')}</h2>
        <p className="parameters-panel__description">
          {t('parameters.generalDescription')}
        </p>
      </header>

      <section className="parameters-panel__section">
        <h3 className="parameters-panel__section-title">{t('parameters.application')}</h3>
        <ModelFormFields names={GENERAL_FIELDS} />
      </section>
    </div>
  )
}
