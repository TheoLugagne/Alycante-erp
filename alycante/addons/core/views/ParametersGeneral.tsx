import type { ViewPatch } from '@/core/viewInheritance'
import { ModelFormFields } from '@/core/ModelFormPage'

export const pageDefinition = {
  id: 'core.parameters.general',
  inherit: 'core.parameters',
  fields: [
    'application_name',
    'default_language',
    'maintenance_mode',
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
] as const

export default function GeneralPanel() {
  return (
    <div className="parameters-panel">
      <header className="parameters-panel__header">
        <h2 className="parameters-panel__title">General</h2>
        <p className="parameters-panel__description">
          Global settings for this Alycante instance.
        </p>
      </header>

      <section className="parameters-panel__section">
        <h3 className="parameters-panel__section-title">Application</h3>
        <ModelFormFields names={GENERAL_FIELDS} />
      </section>
    </div>
  )
}
