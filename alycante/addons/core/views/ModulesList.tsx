import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useModuleName } from '@/core/ModuleContext'
import {
  canInstall,
  canUninstall,
  canUpgrade,
  CORE_MODULE_SLUG,
  fetchModuleCatalog,
  formatModuleVersion,
  installBlockReason,
  installModule,
  type ModuleCatalogEntry,
  uninstallBlockReason,
  uninstallModule,
  upgradeBlockReason,
  upgradeModule,
} from '@/core/modulesApi'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.modules.list',
  name: 'Modules List',
  description: 'Modules List',
  path: '/core/modules',
  fields: ['name', 'slug', 'version', 'state', 'depends'],
  type: 'custom',
  api_route: '/api/modules/',
} as const

function detailPathForSlug(slug: string): string {
  return `/core/modules/${slug}`
}

function formatDependencies(depends: string[]): string {
  return depends.length > 0 ? depends.join(', ') : '—'
}

function StateBadge({ state }: { state: ModuleCatalogEntry['state'] }) {
  const label = state === 'installed' ? 'Installed' : 'Uninstalled'
  return <span className={`module-state-badge module-state-badge--${state}`}>{label}</span>
}

export default function ModulesList({ page }: AddonPageProps) {
  const moduleName = useModuleName()
  const modelName = page.name ?? page.page_id
  const [catalog, setCatalog] = useState<ModuleCatalogEntry[]>([])
  const [initialLoading, setInitialLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [pendingSlug, setPendingSlug] = useState<string | null>(null)

  const loadCatalog = useCallback(async (refresh = false) => {
    if (refresh) {
      setRefreshing(true)
    } else {
      setInitialLoading(true)
      setError(null)
    }

    try {
      const entries = await fetchModuleCatalog()
      setCatalog(entries)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load module catalog.')
    } finally {
      if (refresh) {
        setRefreshing(false)
      } else {
        setInitialLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    void loadCatalog()
  }, [loadCatalog])

  const handleInstall = async (entry: ModuleCatalogEntry) => {
    if (!canInstall(entry, catalog)) {
      return
    }

    setActionError(null)
    setPendingSlug(entry.slug)

    try {
      await installModule(entry.slug)
      window.location.reload()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Install failed.')
      setPendingSlug(null)
    }
  }

  const handleUninstall = async (entry: ModuleCatalogEntry) => {
    if (!canUninstall(entry, catalog)) {
      return
    }

    const confirmed = window.confirm(
      `Uninstall ${entry.name}? This removes its database tables.`,
    )
    if (!confirmed) {
      return
    }

    setActionError(null)
    setPendingSlug(entry.slug)

    try {
      await uninstallModule(entry.slug)
      window.location.reload()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Uninstall failed.')
      setPendingSlug(null)
    }
  }

  const handleUpgrade = async (entry: ModuleCatalogEntry) => {
    if (!canUpgrade(entry)) {
      return
    }

    const targetVersion = entry.version ?? 'latest'
    const confirmed = window.confirm(`Update ${entry.name} to version ${targetVersion}?`)
    if (!confirmed) {
      return
    }

    setActionError(null)
    setPendingSlug(entry.slug)

    try {
      await upgradeModule(entry.slug)
      window.location.reload()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Update failed.')
      setPendingSlug(null)
    }
  }

  if (initialLoading) {
    return <p className="page-status">Loading…</p>
  }

  if (error && catalog.length === 0) {
    return <p className="page-status page-status--error">{error}</p>
  }

  const showModuleTitle = moduleName != null

  return (
    <section className="model-page">
      {showModuleTitle && (
        <header className="model-page__header">
          <h1>{moduleName}</h1>
        </header>
      )}

      <div className="model-page__toolbar">
        {showModuleTitle ? (
          <h2 className="model-page__model-name">{modelName}</h2>
        ) : (
          <h1 className="model-page__model-name">{modelName}</h1>
        )}
        <button type="button" disabled={refreshing} onClick={() => void loadCatalog(true)}>
          {refreshing ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {(error || actionError) && (
        <p className="page-status page-status--error">{actionError ?? error}</p>
      )}

      {catalog.length === 0 ? (
        <p className="page-status">No modules found.</p>
      ) : (
        <table className="model-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Slug</th>
              <th>Version</th>
              <th>State</th>
              <th>Dependencies</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {catalog.map((entry) => {
              const isPending = pendingSlug === entry.slug
              const detailUrl = detailPathForSlug(entry.slug)
              const installReason = installBlockReason(entry, catalog)
              const uninstallReason = uninstallBlockReason(entry, catalog)
              const upgradeReason = upgradeBlockReason(entry)
              const showInstall = entry.state === 'uninstalled'
              const showUninstall = entry.state === 'installed' && entry.slug !== CORE_MODULE_SLUG
              const showUpgrade = entry.state === 'installed'

              return (
                <tr key={entry.slug}>
                  <td>
                    <Link to={detailUrl} state={{ record: entry }}>
                      {entry.name}
                    </Link>
                  </td>
                  <td>
                    <Link to={detailUrl} state={{ record: entry }}>
                      {entry.slug}
                    </Link>
                  </td>
                  <td>{formatModuleVersion(entry)}</td>
                  <td>
                    <StateBadge state={entry.state} />
                  </td>
                  <td>{formatDependencies(entry.depends)}</td>
                  <td>
                    {showInstall && (
                      <button
                        type="button"
                        className="module-action-btn module-action-btn--install"
                        disabled={isPending || !canInstall(entry, catalog)}
                        title={installReason ?? undefined}
                        onClick={() => void handleInstall(entry)}
                      >
                        {isPending ? 'Installing…' : 'Install'}
                      </button>
                    )}
                    {showUpgrade && (
                      <button
                        type="button"
                        className="module-action-btn module-action-btn--upgrade"
                        disabled={isPending || !canUpgrade(entry)}
                        title={upgradeReason ?? undefined}
                        onClick={() => void handleUpgrade(entry)}
                      >
                        {isPending ? 'Updating…' : 'Update'}
                      </button>
                    )}
                    {showUninstall && (
                      <button
                        type="button"
                        className="module-action-btn module-action-btn--uninstall"
                        disabled={isPending || !canUninstall(entry, catalog)}
                        title={uninstallReason ?? undefined}
                        onClick={() => void handleUninstall(entry)}
                      >
                        {isPending ? 'Uninstalling…' : 'Uninstall'}
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </section>
  )
}
