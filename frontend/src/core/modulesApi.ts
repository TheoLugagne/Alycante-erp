export const CORE_MODULE_SLUG = 'core'

export type ModuleState = 'installed' | 'uninstalled'

export interface ModuleCatalogEntry {
  slug: string
  name: string
  version: string | null
  installed_version: string | null
  state: ModuleState
  is_enabled: boolean
  depends: string[]
  discoverable: boolean
}

export interface ModuleActionResponse {
  entry: ModuleCatalogEntry
  catalog: ModuleCatalogEntry[]
}

interface ErrorResponse {
  error?: string
}

const MODULES_API = '/api/modules/'

async function parseErrorResponse(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ErrorResponse
    if (typeof body.error === 'string' && body.error) {
      return body.error
    }
  } catch {
    // ignore JSON parse errors
  }
  return `${response.status} ${response.statusText}`
}

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(url, { cache: 'no-store' })
  if (!response.ok) {
    throw new Error(await parseErrorResponse(response))
  }
  return response.json() as Promise<T>
}

async function postJson<T>(url: string): Promise<T> {
  const response = await fetch(url, { method: 'POST' })
  if (!response.ok) {
    throw new Error(await parseErrorResponse(response))
  }
  return response.json() as Promise<T>
}

export function fetchModuleCatalog(): Promise<ModuleCatalogEntry[]> {
  return fetchJson<ModuleCatalogEntry[]>(MODULES_API)
}

export async function fetchModuleBySlug(slug: string): Promise<ModuleCatalogEntry | null> {
  const catalog = await fetchModuleCatalog()
  return catalog.find((entry) => entry.slug === slug) ?? null
}

export function installModule(slug: string): Promise<ModuleActionResponse> {
  return postJson<ModuleActionResponse>(`/api/modules/${slug}/install/`)
}

export function uninstallModule(slug: string): Promise<ModuleActionResponse> {
  return postJson<ModuleActionResponse>(`/api/modules/${slug}/uninstall/`)
}

export function upgradeModule(slug: string): Promise<ModuleActionResponse> {
  return postJson<ModuleActionResponse>(`/api/modules/${slug}/upgrade/`)
}

export function formatModuleVersion(entry: ModuleCatalogEntry): string {
  const available = entry.version
  const installed = entry.installed_version

  if (entry.state === 'installed' && installed && available && installed !== available) {
    return `${installed} → ${available}`
  }

  return available ?? installed ?? '—'
}

function installedSlugs(catalog: ModuleCatalogEntry[]): Set<string> {
  return new Set(catalog.filter((entry) => entry.state === 'installed').map((entry) => entry.slug))
}

function missingDependencies(entry: ModuleCatalogEntry, catalog: ModuleCatalogEntry[]): string[] {
  const installed = installedSlugs(catalog)
  return entry.depends.filter((dependency) => !installed.has(dependency))
}

function installedDependents(entry: ModuleCatalogEntry, catalog: ModuleCatalogEntry[]): string[] {
  return catalog
    .filter((other) => other.state === 'installed' && other.slug !== entry.slug)
    .filter((other) => other.depends.includes(entry.slug))
    .map((other) => other.slug)
}

export function canInstall(entry: ModuleCatalogEntry, catalog: ModuleCatalogEntry[]): boolean {
  if (entry.state !== 'uninstalled') {
    return false
  }
  if (!entry.discoverable) {
    return false
  }
  return missingDependencies(entry, catalog).length === 0
}

export function canUninstall(entry: ModuleCatalogEntry, catalog: ModuleCatalogEntry[]): boolean {
  if (entry.state !== 'installed') {
    return false
  }
  if (entry.slug === CORE_MODULE_SLUG) {
    return false
  }
  return installedDependents(entry, catalog).length === 0
}

export function canUpgrade(entry: ModuleCatalogEntry): boolean {
  return entry.state === 'installed' && entry.discoverable
}

export function installBlockReason(
  entry: ModuleCatalogEntry,
  catalog: ModuleCatalogEntry[],
): string | null {
  if (entry.state !== 'uninstalled') {
    return null
  }
  if (!entry.discoverable) {
    return 'This module is not discoverable under the configured addons path.'
  }
  const missing = missingDependencies(entry, catalog)
  if (missing.length > 0) {
    return `Install dependencies first: ${missing.join(', ')}`
  }
  return null
}

export function uninstallBlockReason(
  entry: ModuleCatalogEntry,
  catalog: ModuleCatalogEntry[],
): string | null {
  if (entry.slug === CORE_MODULE_SLUG || entry.state !== 'installed') {
    return null
  }
  const dependents = installedDependents(entry, catalog)
  if (dependents.length > 0) {
    return `Uninstall dependent module(s) first: ${dependents.join(', ')}`
  }
  return null
}

export function upgradeBlockReason(entry: ModuleCatalogEntry): string | null {
  if (entry.state !== 'installed') {
    return null
  }
  if (!entry.discoverable) {
    return 'This module is not discoverable under the configured addons path.'
  }
  return null
}
