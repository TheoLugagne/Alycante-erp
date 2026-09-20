import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { messageFromApiError } from '../apiError'
import { dedupedFetchJson, listApiRouteForModel } from '../api'
import { useListPageForModel } from '../PagePathsContext'
import type { ModelRecord } from '../types'
import { buildSearchUrl } from './buildSearchUrl'

const DEBOUNCE_MS = 300

export interface UseSearchResult {
  rows: ModelRecord[]
  loading: boolean
  error: string | null
  columns: string[]
}

export function useSearch(model: string, query: string): UseSearchResult {
  const { t } = useTranslation()
  const listPage = useListPageForModel(model)
  const [debouncedQuery, setDebouncedQuery] = useState(query)
  const [rows, setRows] = useState<ModelRecord[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const apiRoute = listPage?.api_route ?? listApiRouteForModel(model)
  const searchConfig = listPage?.search
  const columns = listPage?.fields?.length ? listPage.fields : ['name']

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery(query), DEBOUNCE_MS)
    return () => window.clearTimeout(timer)
  }, [query])

  useEffect(() => {
    let cancelled = false

    async function load() {
      setLoading(true)
      setError(null)

      try {
        const url = buildSearchUrl(apiRoute, searchConfig, debouncedQuery)
        const data = await dedupedFetchJson<ModelRecord[]>(url)
        if (!cancelled) {
          setRows(data)
        }
      } catch (err) {
        if (!cancelled) {
          setRows([])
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
  }, [apiRoute, searchConfig, debouncedQuery, t])

  return { rows, loading, error, columns }
}
