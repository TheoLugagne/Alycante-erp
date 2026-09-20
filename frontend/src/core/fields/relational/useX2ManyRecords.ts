import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { fetchModelNameGet } from '../../api'
import { messageFromApiError } from '../../apiError'
import { parseRelationalRef, parseX2ManyValue, recordDisplayName } from '../parseValues'
import type { RelationalRef, X2ManyRecord } from '../types'

export interface UseX2ManyRecordsResult {
  records: RelationalRef[]
  loading: boolean
  error: string | null
}

function recordsFromValue(
  ids: number[],
  records: X2ManyRecord[] | undefined,
): RelationalRef[] | null {
  if (!records?.length) {
    return null
  }

  const byId = new Map(records.map((record) => [record.id, record]))
  const resolved = ids
    .map((id) => {
      const record = byId.get(id)
      if (record) {
        return {
          id: record.id,
          display_name: recordDisplayName(record),
        }
      }
      return parseRelationalRef({ id, display_name: `#${id}` })
    })
    .filter((record): record is RelationalRef => record != null)

  if (resolved.length !== ids.length) {
    return null
  }

  return resolved
}

export function useX2ManyRecords(
  modelName: string | null | undefined,
  value: unknown,
): UseX2ManyRecordsResult {
  const { t } = useTranslation()
  const parsed = useMemo(() => parseX2ManyValue(value), [value])
  const ids = useMemo(() => parsed?.ids ?? [], [parsed])
  const idsKey = ids.join(',')
  const embedded = useMemo(
    () => (parsed ? recordsFromValue(parsed.ids, parsed.records) : null),
    [parsed],
  )

  const [fetched, setFetched] = useState<RelationalRef[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (embedded) {
      setFetched([])
      setLoading(false)
      setError(null)
      return
    }

    if (!modelName || ids.length === 0) {
      setFetched([])
      setLoading(false)
      setError(null)
      return
    }

    let cancelled = false

    async function load() {
      setLoading(true)
      setError(null)

      try {
        const records = await fetchModelNameGet(modelName!, ids)
        if (!cancelled) {
          const byId = new Map(records.map((record) => [record.id, record]))
          setFetched(
            ids.map(
              (id) => byId.get(id) ?? { id, display_name: `#${id}` },
            ),
          )
        }
      } catch (err) {
        if (!cancelled) {
          setFetched(ids.map((id) => ({ id, display_name: `#${id}` })))
          setError(
            messageFromApiError(err, t, {
              forbiddenKey: 'search.forbidden',
              fallbackKey: 'errors.failedLoadRecords',
            }),
          )
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    void load()

    return () => {
      cancelled = true
    }
  }, [embedded, ids, idsKey, modelName, t])

  if (!parsed || ids.length === 0) {
    return { records: [], loading: false, error: null }
  }

  if (embedded) {
    return { records: embedded, loading: false, error: null }
  }

  return { records: fetched, loading, error }
}
