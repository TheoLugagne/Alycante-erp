import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { fetchModelRecordsRead } from '../../api'
import { messageFromApiError } from '../../apiError'
import { parseX2ManyValue } from '../parseValues'
import type { X2ManyRecord } from '../types'
import {
  draftRecordsFromValue,
  persistedX2ManyIds,
} from './x2manyRecordUtils'

export interface UseX2ManyRowsResult {
  rows: X2ManyRecord[]
  loading: boolean
  error: string | null
}

function isFullRecord(record: X2ManyRecord, columns: string[]): boolean {
  return columns.every((column) => column in record)
}

function rowsFromEmbedded(
  ids: number[],
  records: X2ManyRecord[] | undefined,
  columns: string[],
): X2ManyRecord[] | null {
  if (!records?.length || ids.length === 0) {
    return null
  }

  const byId = new Map(records.map((record) => [record.id, record]))
  const resolved = ids
    .map((id) => byId.get(id))
    .filter((record): record is X2ManyRecord => record != null)

  if (resolved.length !== ids.length) {
    return null
  }

  if (!resolved.every((record) => isFullRecord(record, columns))) {
    return null
  }

  return resolved
}

function appendDraftRows(rows: X2ManyRecord[], parsed: ReturnType<typeof parseX2ManyValue>): X2ManyRecord[] {
  const drafts = draftRecordsFromValue(parsed)
  if (drafts.length === 0) {
    return rows
  }
  const seen = new Set(rows.map((row) => row.id))
  return [...rows, ...drafts.filter((draft) => !seen.has(draft.id))]
}

export function useX2ManyRows(
  modelName: string | null | undefined,
  value: unknown,
  columns: string[],
): UseX2ManyRowsResult {
  const { t } = useTranslation()
  const parsed = useMemo(() => parseX2ManyValue(value), [value])
  const ids = useMemo(() => persistedX2ManyIds(parsed?.ids ?? []), [parsed])
  const idsKey = ids.join(',')
  const columnsKey = columns.join(',')
  const draftRows = useMemo(() => draftRecordsFromValue(parsed), [parsed])
  const embedded = useMemo(
    () => (parsed ? rowsFromEmbedded(ids, parsed.records, columns) : null),
    [columns, ids, parsed],
  )

  const [fetched, setFetched] = useState<X2ManyRecord[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (embedded) {
      setFetched([])
      setLoading(false)
      setError(null)
      return
    }

    if (!modelName || columns.length === 0) {
      setFetched([])
      setLoading(false)
      setError(null)
      return
    }

    if (ids.length === 0) {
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
        const records = await fetchModelRecordsRead(modelName!, ids, columns)
        if (!cancelled) {
          const byId = new Map(records.map((record) => [record.id, record]))
          setFetched(
            ids.map((id) => byId.get(id) ?? { id, display_name: `#${id}` }),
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
  }, [columns, columnsKey, embedded, ids, idsKey, modelName, t])

  if (!parsed) {
    return { rows: [], loading: false, error: null }
  }

  if (draftRows.length > 0 && ids.length === 0) {
    return { rows: draftRows, loading: false, error: null }
  }

  if (ids.length === 0) {
    return { rows: [], loading: false, error: null }
  }

  if (embedded) {
    return { rows: appendDraftRows(embedded, parsed), loading: false, error: null }
  }

  return { rows: appendDraftRows(fetched, parsed), loading, error }
}
