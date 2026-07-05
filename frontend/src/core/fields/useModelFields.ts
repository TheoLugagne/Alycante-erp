import { useEffect, useMemo, useState } from 'react'
import { fetchModelFields } from '../api'
import type { FieldMeta } from './types'

export function useModelFields(modelName: string | undefined) {
  const [fields, setFields] = useState<FieldMeta[]>([])
  const [loading, setLoading] = useState(Boolean(modelName))
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!modelName) {
      setFields([])
      setLoading(false)
      setError(null)
      return
    }

    let cancelled = false
    setLoading(true)
    setError(null)

    void fetchModelFields(modelName)
      .then((data) => {
        if (!cancelled) {
          setFields(data)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load field metadata.')
          setFields([])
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

  return { fields, fieldsByName, loading, error }
}
