import { dedupedFetchJson } from './dedupedFetch'
import type { FieldMeta } from './fields/types'
import type { MenuNode, ModelRecord, PageDefinition, StyleDefinition } from './types'

const modelFieldsCache = new Map<string, FieldMeta[]>()

async function fetchJson<T>(url: string): Promise<T> {
  return dedupedFetchJson<T>(url)
}

export function fetchMenus(): Promise<MenuNode[]> {
  return fetchJson<MenuNode[]>('/api/menus/')
}

export function fetchPages(): Promise<PageDefinition[]> {
  return fetchJson<PageDefinition[]>('/api/pages/')
}

export function fetchStyles(): Promise<StyleDefinition[]> {
  return fetchJson<StyleDefinition[]>('/api/styles/')
}

export function apiRouteForRecord(apiRoute: string, recordId: string | number): string {
  return apiRoute.replace('<id>', String(recordId))
}

export async function fetchModelFields(modelName: string): Promise<FieldMeta[]> {
  const cached = modelFieldsCache.get(modelName)
  if (cached) {
    return cached
  }

  const fields = await fetchJson<FieldMeta[]>(`/api/models/${modelName}/fields/`)
  modelFieldsCache.set(modelName, fields)
  return fields
}

export interface ModelOnchangeRequest {
  field: string
  values: ModelRecord
  recordId?: number
}

interface ModelOnchangeResponse {
  values: ModelRecord
}

async function parseApiError(response: Response): Promise<string> {
  const body = (await response.json().catch(() => null)) as { error?: string } | null
  return body?.error ?? `${response.status} ${response.statusText}`
}

export async function fetchModelOnchange(
  modelName: string,
  request: ModelOnchangeRequest,
): Promise<ModelRecord> {
  const body: ModelRecord = {
    field: request.field,
    values: request.values,
  }
  if (request.recordId != null) {
    body.record_id = request.recordId
  }

  const data = await dedupedFetchJson<ModelOnchangeResponse>(
    `/api/models/${modelName}/onchange/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    parseApiError,
  )
  return data.values ?? {}
}

export { dedupedFetchJson }
