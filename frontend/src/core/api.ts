import { dedupedFetchJson } from './dedupedFetch'
import type { FieldMeta, ModelFieldsMetadata, ModelFormTriggers, RelationalRef, X2ManyRecord } from './fields/types'
import { apiPrefixFromModel } from './pageMeta'
import type { MenuNode, ModelRecord, PageDefinition, StyleDefinition } from './types'

const modelFieldsCache = new Map<string, ModelFieldsMetadata>()

export function clearModelFieldsCache(): void {
  modelFieldsCache.clear()
}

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

export function listApiRouteForModel(modelName: string): string {
  return `/api/${apiPrefixFromModel(modelName)}/`
}

export async function fetchModelNameGet(
  modelName: string,
  ids: number[],
): Promise<RelationalRef[]> {
  if (ids.length === 0) {
    return []
  }

  return dedupedFetchJson<RelationalRef[]>(
    `/api/models/${modelName}/name_get/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ids }),
    },
    parseApiError,
  )
}

export async function fetchModelRecordsRead(
  modelName: string,
  ids: number[],
  fields?: string[],
): Promise<X2ManyRecord[]> {
  if (ids.length === 0) {
    return []
  }

  const body: Record<string, unknown> = { ids }
  if (fields?.length) {
    body.fields = fields
  }

  return dedupedFetchJson<X2ManyRecord[]>(
    `/api/models/${modelName}/read/`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    parseApiError,
  )
}

export async function createModelRecord(
  modelName: string,
  payload: ModelRecord,
): Promise<ModelRecord> {
  return dedupedFetchJson<ModelRecord>(
    listApiRouteForModel(modelName),
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    parseApiError,
  )
}

export async function patchModelRecord(
  modelName: string,
  recordId: number,
  payload: ModelRecord,
): Promise<ModelRecord> {
  return dedupedFetchJson<ModelRecord>(
    apiRouteForRecord(`/api/${apiPrefixFromModel(modelName)}/<id>/`, recordId),
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    parseApiError,
  )
}

export async function fetchModelFieldsMetadata(modelName: string): Promise<ModelFieldsMetadata> {
  const cached = modelFieldsCache.get(modelName)
  if (cached) {
    return cached
  }

  const metadata = await fetchJson<ModelFieldsMetadata>(`/api/models/${modelName}/fields/`)
  modelFieldsCache.set(modelName, metadata)
  return metadata
}

export async function fetchModelFields(modelName: string): Promise<FieldMeta[]> {
  const metadata = await fetchModelFieldsMetadata(modelName)
  return metadata.fields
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
