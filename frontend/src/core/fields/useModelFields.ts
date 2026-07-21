import { useEffect, useMemo, useState } from 'react'
import { fetchModelFieldsMetadata } from '../api'
import type { FieldMeta, ModelFormTriggers } from './types'

const EMPTY_FORM_TRIGGERS: ModelFormTriggers = { onchange: [], compute: [] }

export function useModelFields(modelName: string | undefined) {
  const [fields, setFields] = useState<FieldMeta[]>([])
  const [formTriggers, setFormTriggers] = useState<ModelFormTriggers>(EMPTY_FORM_TRIGGERS)
  const [loading, setLoading] = useState(Boolean(modelName))
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!modelName) {
      setFields([])
      setFormTriggers(EMPTY_FORM_TRIGGERS)
      setLoading(false)
      setError(null)
      return
    }

    let cancelled = false
    setLoading(true)
    setError(null)

    void fetchModelFieldsMetadata(modelName)
      .then((data) => {
        if (!cancelled) {
          setFields(data.fields)
          setFormTriggers(data.form_triggers)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load field metadata.')
          setFields([])
          setFormTriggers(EMPTY_FORM_TRIGGERS)
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [modelName])

  const fieldsByName = useMemo(
    () => new Map(fields.map((field) => [field.name, field])),
    [fields],
  )

  return { fields, fieldsByName, formTriggers, loading, error }
}
