import { useEffect, useState } from 'react'
import type { ViewPatch } from '@/core/viewInheritance'

export const pageDefinition = {
  id: 'core.parameters.general',
  inherit: 'core.parameters',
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

interface HealthResponse {
  status: string
  models: string[]
}

async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/health/')
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`)
  }
  return response.json() as Promise<HealthResponse>
}

export default function GeneralPanel() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [healthError, setHealthError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    void fetchHealth()
      .then((payload) => {
        if (!cancelled) {
          setHealth(payload)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setHealthError(err instanceof Error ? err.message : 'Failed to load instance status.')
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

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
        <form className="parameters-form" onSubmit={(event) => event.preventDefault()}>
          <label className="parameters-form__field">
            <span className="parameters-form__label">Application name</span>
            <input type="text" defaultValue="Alycante" disabled />
          </label>
          <label className="parameters-form__field">
            <span className="parameters-form__label">Default language</span>
            <select defaultValue="en" disabled>
              <option value="en">English</option>
              <option value="fr">Français</option>
            </select>
          </label>
          <label className="parameters-form__field parameters-form__field--checkbox">
            <input type="checkbox" disabled />
            <span className="parameters-form__label">Maintenance mode</span>
          </label>
          <p className="parameters-form__hint">
            Saving settings is not available yet. This form previews the general parameters layout.
          </p>
          <button type="submit" className="parameters-form__submit" disabled>
            Save
          </button>
        </form>
      </section>

      <section className="parameters-panel__section">
        <h3 className="parameters-panel__section-title">Instance</h3>
        {healthError && <p className="page-status page-status--error">{healthError}</p>}
        {health && (
          <dl className="parameters-info">
            <div className="parameters-info__row">
              <dt>Status</dt>
              <dd>{health.status}</dd>
            </div>
            <div className="parameters-info__row">
              <dt>Registered models</dt>
              <dd>{health.models.length}</dd>
            </div>
          </dl>
        )}
      </section>
    </div>
  )
}
