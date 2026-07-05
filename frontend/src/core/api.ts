import type { FieldMeta } from './fields/types'
import type { MenuNode, PageDefinition, StyleDefinition } from './types'

const modelFieldsCache = new Map<string, FieldMeta[]>()

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(url)
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${response.statusText}`)
  }
  return response.json() as Promise<T>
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
