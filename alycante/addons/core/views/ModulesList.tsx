import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { useModule } from '@/core/ModuleContext'
import {
  canInstall,
  canUninstall,
  canUpgrade,
  CORE_MODULE_SLUG,
  fetchModuleCatalog,
  formatModuleVersion,
  installBlockReason,
  installModule,
  type ModuleActionResponse,
  type ModuleCatalogEntry,
  uninstallBlockReason,
  uninstallModule,
  upgradeBlockReason,
  upgradeModule,
} from '@/core/modulesApi'
import { reloadApp } from '@/core/reloadApp'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.modules.list',
  name: 'Modules List',
  description: 'Modules List',
  model: 'core.module',
  path: '/core/modules',
  fields: ['name', 'slug', 'version', 'state', 'depends'],
  type: 'list',
  api_route: '/api/modules/',
} as const

function detailPathForSlug(slug: string): string {
  return `/core/modules/${slug}`
}

function formatDependencies(depends: string[]): string {
  return depends.length > 0 ? depends.join(', ') : '—'
}

type ModuleAction = 'install' | 'uninstall' | 'upgrade'

interface PendingModuleAction {
  slug: string
  action: ModuleAction
}

function isActionPending(
  pendingAction: PendingModuleAction | null,
  slug: string,
  action: ModuleAction,
): boolean {
  return pendingAction?.slug === slug && pendingAction.action === action
}

function isRowPending(
  pendingAction: PendingModuleAction | null,
  slug: string,
): boolean {
  return pendingAction?.slug === slug
}

function StateBadge({ state }: { state: ModuleCatalogEntry['state'] }) {
  const { t } = useTranslation()
  const label = state === 'installed' ? t('modules.installed') : t('modules.uninstalled')
  return <span className={`module-state-badge module-state-badge--${state}`}>{label}</span>
}

export default function ModulesList({ page }: AddonPageProps) {
  const { t } = useTranslation()
  const { name: moduleName } = useModule()
  const modelName = page.name ?? page.page_id
  const [catalog, setCatalog] = useState<ModuleCatalogEntry[]>([])
  const [initialLoading, setInitialLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [pendingAction, setPendingAction] = useState<PendingModuleAction | null>(null)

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
      setError(err instanceof Error ? err.message : t('errors.failedLoadCatalog'))
    } finally {
      if (refresh) {
        setRefreshing(false)
      } else {
        setInitialLoading(false)
      }
    }
  }, [t])

  useEffect(() => {
    void loadCatalog()
  }, [loadCatalog])

  const runModuleAction = useCallback(
    async (
      entry: ModuleCatalogEntry,
      action: ModuleAction,
      perform: (slug: string) => Promise<ModuleActionResponse>,
    ) => {
      setActionError(null)
      setPendingAction({ slug: entry.slug, action })

      try {
        await perform(entry.slug)
        reloadApp()
      } catch (err) {
        try {
          const freshCatalog = await fetchModuleCatalog()
          setCatalog(freshCatalog)
        } catch {
          // keep the existing catalog when refresh also fails
        }
        setActionError(err instanceof Error ? err.message : t('status.actionFailed'))
      } finally {
        setPendingAction(null)
      }
    },
    [t],
  )

  const handleInstall = async (entry: ModuleCatalogEntry) => {
    if (!canInstall(entry, catalog)) {
      return
    }

    await runModuleAction(entry, 'install', installModule)
  }

  const handleUninstall = async (entry: ModuleCatalogEntry) => {
    if (!canUninstall(entry, catalog)) {
      return
    }

    const confirmed = window.confirm(
      t('confirm.uninstallModule', { name: entry.name }),
    )
    if (!confirmed) {
      return
    }

    await runModuleAction(entry, 'uninstall', uninstallModule)
  }

  const handleUpgrade = async (entry: ModuleCatalogEntry) => {
    if (!canUpgrade(entry)) {
      return
    }

    const targetVersion = entry.version ?? 'latest'
    const confirmed = window.confirm(
      t('confirm.updateModule', { name: entry.name, version: targetVersion }),
    )
    if (!confirmed) {
      return
    }

    await runModuleAction(entry, 'upgrade', upgradeModule)
  }

  if (initialLoading) {
    return <p className="page-status">{t('status.loading')}</p>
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
          {refreshing ? t('actions.refreshing') : t('actions.refresh')}
        </button>
      </div>

      {(error || actionError) && (
        <p className="page-status page-status--error">{actionError ?? error}</p>
      )}

      {catalog.length === 0 ? (
        <p className="page-status">{t('status.noModules')}</p>
      ) : (
        <table className="model-table">
          <thead>
            <tr>
              <th>{t('modules.name')}</th>
              <th>{t('modules.slug')}</th>
              <th>{t('modules.version')}</th>
              <th>{t('modules.state')}</th>
              <th>{t('modules.dependencies')}</th>
              <th>{t('modules.actions')}</th>
            </tr>
          </thead>
          <tbody>
            {catalog.map((entry) => {
              const rowPending = isRowPending(pendingAction, entry.slug)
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
                        disabled={rowPending || !canInstall(entry, catalog)}
                        title={installReason ?? undefined}
                        onClick={() => void handleInstall(entry)}
                      >
                        {isActionPending(pendingAction, entry.slug, 'install')
                          ? t('actions.installing')
                          : t('actions.install')}
                      </button>
                    )}
                    {showUpgrade && (
                      <button
                        type="button"
                        className="module-action-btn module-action-btn--upgrade"
                        disabled={rowPending || !canUpgrade(entry)}
                        title={upgradeReason ?? undefined}
                        onClick={() => void handleUpgrade(entry)}
                      >
                        {isActionPending(pendingAction, entry.slug, 'upgrade')
                          ? t('actions.updating')
                          : t('actions.update')}
                      </button>
                    )}
                    {showUninstall && (
                      <button
                        type="button"
                        className="module-action-btn module-action-btn--uninstall"
                        disabled={rowPending || !canUninstall(entry, catalog)}
                        title={uninstallReason ?? undefined}
                        onClick={() => void handleUninstall(entry)}
                      >
                        {isActionPending(pendingAction, entry.slug, 'uninstall')
                          ? t('actions.uninstalling')
                          : t('actions.uninstall')}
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
