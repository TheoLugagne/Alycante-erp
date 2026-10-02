import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  fetchListColumns,
  saveListColumns,
  type ListColumnRecord,
} from '../api'
import { useModelFields } from '../fields/useModelFields'
import {
  buildPanelFields,
  reorderVisibleColumns,
  visibleColumnNames,
  withColumnVisibility,
  type ColumnPanelField,
  type ListSort,
} from './layout'

export interface UseListColumnsResult {
  visibleColumns: string[]
  sort: ListSort | null
  toggleSort: (field: string) => void
  configurable: boolean
  ready: boolean
  settingsOpen: boolean
  setSettingsOpen: (open: boolean) => void
  panelFields: ColumnPanelField[]
  toggleField: (fieldName: string, visible: boolean) => void
  moveColumn: (source: string, target: string) => void
  error: string | null
}

export function useListColumns(
  pageId: string | undefined,
  modelName: string | undefined,
  fallbackFields: string[],
): UseListColumnsResult {
  const fallbackKey = fallbackFields.join('\0')
  const fallback = useMemo(
    () => (fallbackKey ? fallbackKey.split('\0') : []),
    [fallbackKey],
  )
  const { fields } = useModelFields(modelName)
  const modelFields = fields ?? []
  const [records, setRecords] = useState<ListColumnRecord[] | null>(null)
  const [ready, setReady] = useState(!pageId)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [sort, setSort] = useState<ListSort | null>(null)
  const [error, setError] = useState<string | null>(null)
  const recordsRef = useRef<ListColumnRecord[] | null>(null)
  const readyRef = useRef(!pageId)
  const saveIdRef = useRef(0)

  useEffect(() => {
    recordsRef.current = records
  }, [records])

  useEffect(() => {
    if (!pageId) {
      setRecords(null)
      setReady(true)
      readyRef.current = true
      setError(null)
      return
    }

    let cancelled = false
    setReady(false)
    readyRef.current = false
    setError(null)

    void fetchListColumns(pageId)
      .then((rows) => {
        if (!cancelled) {
          setRecords(rows)
          setReady(true)
          readyRef.current = true
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setRecords(null)
          setReady(true)
          readyRef.current = true
          setError(err instanceof Error ? err.message : 'Failed to load columns.')
        }
      })

    return () => {
      cancelled = true
    }
  }, [pageId])

  const visibleColumns = useMemo(
    () => visibleColumnNames(records, fallback),
    [fallback, records],
  )
  const panelFields = useMemo(
    () => buildPanelFields(modelFields, fallback, records),
    [fallback, modelFields, records],
  )

  const persist = useCallback(
    (next: ListColumnRecord[]) => {
      const previous = recordsRef.current
      const saveId = saveIdRef.current + 1
      saveIdRef.current = saveId
      recordsRef.current = next
      setRecords(next)
      if (!pageId) {
        return
      }

      void saveListColumns(
        pageId,
        next.map((record) => ({
          field_name: record.field_name,
          is_hidden: record.is_hidden,
          sequence: record.sequence,
        })),
      )
        .then((saved) => {
          if (saveIdRef.current !== saveId) {
            return
          }
          recordsRef.current = saved
          setRecords(saved)
          setError(null)
        })
        .catch((err: unknown) => {
          if (saveIdRef.current !== saveId) {
            return
          }
          recordsRef.current = previous
          setRecords(previous)
          setError(err instanceof Error ? err.message : 'Failed to save columns.')
        })
    },
    [pageId],
  )

  const toggleSort = useCallback((field: string) => {
    setSort((current) => {
      if (current?.field !== field) {
        return { field, direction: 'asc' }
      }
      return { field, direction: current.direction === 'asc' ? 'desc' : 'asc' }
    })
  }, [])

  const toggleField = useCallback(
    (fieldName: string, visible: boolean) => {
      if (!pageId || !readyRef.current) {
        return
      }
      persist(withColumnVisibility(recordsRef.current, fallback, fieldName, visible))
    },
    [fallback, pageId, persist],
  )

  const moveColumn = useCallback(
    (source: string, target: string) => {
      if (!pageId || !readyRef.current || source === target) {
        return
      }
      persist(reorderVisibleColumns(recordsRef.current, fallback, source, target))
    },
    [fallback, pageId, persist],
  )

  return {
    visibleColumns,
    sort,
    toggleSort,
    configurable: Boolean(pageId),
    ready,
    settingsOpen,
    setSettingsOpen,
    panelFields,
    toggleField,
    moveColumn,
    error,
  }
}
