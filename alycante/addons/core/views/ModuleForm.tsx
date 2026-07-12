import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { useModule } from '@/core/ModuleContext'
import {
  canInstall,
  canUninstall,
  canUpgrade,
  CORE_MODULE_SLUG,
  fetchModuleBySlug,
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
  id: 'core.module.form',
  name: 'Module Form',
  description: 'Module Form',
  path: '/core/modules/:slug',
  fields: ['name', 'slug', 'version', 'installed_version', 'state', 'depends', 'discoverable', 'is_enabled'],
  type: 'form',
  api_route: '/api/modules/',
} as const

const LIST_PATH = '/core/modules'

function formatDependencies(depends: string[]): string {
  return depends.length > 0 ? depends.join(', ') : '—'
}

function formatBoolean(value: boolean): string {
  return value ? 'Yes' : 'No'
}

function StateBadge({ state }: { state: ModuleCatalogEntry['state'] }) {
  const label = state === 'installed' ? 'Installed' : 'Uninstalled'
  return <span className={`module-state-badge module-state-badge--${state}`}>{label}</span>
}

function prefetchedEntry(
  state: { record?: ModuleCatalogEntry } | null,
  slug: string | undefined,
): ModuleCatalogEntry | null {
  if (!slug || !state?.record || state.record.slug !== slug) {
    return null
  }
  return state.record
}

type ModuleAction = 'install' | 'uninstall' | 'upgrade'

const PENDING_ACTION_LABELS: Record<ModuleAction, string> = {
  install: 'Installing…',
  upgrade: 'Updating…',
  uninstall: 'Uninstalling…',
}

export default function ModuleForm({ page }: AddonPageProps) {
  const { name: moduleName } = useModule()
  const { slug } = useParams<{ slug: string }>()
  const location = useLocation()
  const navigationState = location.state as { record?: ModuleCatalogEntry } | null

  const [entry, setEntry] = useState<ModuleCatalogEntry | null>(() =>
    prefetchedEntry(navigationState, slug),
  )
  const [catalog, setCatalog] = useState<ModuleCatalogEntry[]>([])
  const [loading, setLoading] = useState(() => prefetchedEntry(navigationState, slug) == null)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [pendingAction, setPendingAction] = useState<ModuleAction | null>(null)

  const loadEntry = useCallback(async (refresh = false) => {
    if (!slug) {
      setError('Missing module slug.')
      setLoading(false)
      return
    }

    if (refresh) {
      setRefreshing(true)
    } else {
      setLoading(true)
      setError(null)
    }

    try {
      const [moduleEntry, moduleCatalog] = await Promise.all([
        fetchModuleBySlug(slug),
        fetchModuleCatalog(),
      ])
      setEntry(moduleEntry)
      setCatalog(moduleCatalog)
      setError(moduleEntry ? null : 'Module not found.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load module.')
    } finally {
      if (refresh) {
        setRefreshing(false)
      } else {
        setLoading(false)
      }
    }
  }, [slug])

  useEffect(() => {
    const cached = prefetchedEntry(navigationState, slug)
    if (cached) {
      setEntry(cached)
      setLoading(false)
      setError(null)
      void fetchModuleCatalog()
        .then(setCatalog)
        .catch(() => {
          // catalog is only needed for dependency checks; ignore prefetch errors
        })
      return
    }
    void loadEntry()
  }, [slug, navigationState, loadEntry])

  const runModuleAction = useCallback(
    async (
      action: ModuleAction,
      perform: (slug: string) => Promise<ModuleCatalogEntry>,
    ) => {
      if (!entry) {
        return
      }

      setActionError(null)
      setPendingAction(action)

      try {
        const updated = await perform(entry.slug)
        const freshCatalog = await fetchModuleCatalog()
        setEntry(updated)
        setCatalog(freshCatalog)
        setActionError(null)
      } catch (err) {
        try {
          const freshCatalog = await fetchModuleCatalog()
          setCatalog(freshCatalog)
          const refreshedEntry = freshCatalog.find((item) => item.slug === entry.slug) ?? null
          setEntry(refreshedEntry)
        } catch {
          // keep the existing entry when refresh also fails
        }
        setActionError(err instanceof Error ? err.message : 'Action failed.')
      } finally {
        setPendingAction(null)
      }
    },
    [entry],
  )

  const handleInstall = async () => {
    if (!entry || !canInstall(entry, catalog)) {
      return
    }

    await runModuleAction('install', installModule)
  }

  const handleUninstall = async () => {
    if (!entry || !canUninstall(entry, catalog)) {
      return
    }

    const confirmed = window.confirm(
      `Uninstall ${entry.name}? This removes its database tables.`,
    )
    if (!confirmed) {
      return
    }

    await runModuleAction('uninstall', uninstallModule)
  }

  const handleUpgrade = async () => {
    if (!entry || !canUpgrade(entry)) {
      return
    }

    const targetVersion = entry.version ?? 'latest'
    const confirmed = window.confirm(`Update ${entry.name} to version ${targetVersion}?`)
    if (!confirmed) {
      return
    }

    await runModuleAction('upgrade', upgradeModule)
  }

  if (loading) {
    return <p className="page-status">Loading…</p>
  }

  if (error || !entry) {
    return <p className="page-status page-status--error">{error ?? 'Module not found.'}</p>
  }

  const installReason = installBlockReason(entry, catalog)
  const uninstallReason = uninstallBlockReason(entry, catalog)
  const upgradeReason = upgradeBlockReason(entry)
  const showInstall = entry.state === 'uninstalled'
  const showUninstall = entry.state === 'installed' && entry.slug !== CORE_MODULE_SLUG
  const showUpgrade = entry.state === 'installed'
  const modelName = page.name ?? page.page_id
  const actionPending = pendingAction != null

  return (
    <section className="model-page">
      <header className="model-page__header">
        <div>
          <p className="model-page__back">
            <Link to={LIST_PATH}>← Back to list</Link>
          </p>
          {moduleName != null ? (
            <>
              <h1>{moduleName}</h1>
              <h2 className="model-page__model-name">{modelName}</h2>
            </>
          ) : (
            <h1 className="model-page__model-name">{modelName}</h1>
          )}
        </div>
        <button type="button" disabled={refreshing} onClick={() => void loadEntry(true)}>
          {refreshing ? 'Refreshing…' : 'Refresh'}
        </button>
      </header>

      {actionError && <p className="page-status page-status--error">{actionError}</p>}

      <div className="model-page__actions">
        {showInstall && (
          <>
            <button
              type="button"
              className="module-action-btn module-action-btn--install"
              disabled={actionPending || !canInstall(entry, catalog)}
              title={installReason ?? undefined}
              onClick={() => void handleInstall()}
            >
              {pendingAction === 'install' ? PENDING_ACTION_LABELS.install : 'Install'}
            </button>
            {installReason && <p className="module-action-hint">{installReason}</p>}
          </>
        )}
        {showUpgrade && (
          <>
            <button
              type="button"
              className="module-action-btn module-action-btn--upgrade"
              disabled={actionPending || !canUpgrade(entry)}
              title={upgradeReason ?? undefined}
              onClick={() => void handleUpgrade()}
            >
              {pendingAction === 'upgrade' ? PENDING_ACTION_LABELS.upgrade : 'Update'}
            </button>
            {upgradeReason && <p className="module-action-hint">{upgradeReason}</p>}
          </>
        )}
        {showUninstall && (
          <>
            <button
              type="button"
              className="module-action-btn module-action-btn--uninstall"
              disabled={actionPending || !canUninstall(entry, catalog)}
              title={uninstallReason ?? undefined}
              onClick={() => void handleUninstall()}
            >
              {pendingAction === 'uninstall' ? PENDING_ACTION_LABELS.uninstall : 'Uninstall'}
            </button>
            {uninstallReason && <p className="module-action-hint">{uninstallReason}</p>}
          </>
        )}
      </div>

      <dl className="model-detail">
        <div className="model-detail__row">
          <dt>name</dt>
          <dd>{entry.name}</dd>
        </div>
        <div className="model-detail__row">
          <dt>slug</dt>
          <dd>{entry.slug}</dd>
        </div>
        <div className="model-detail__row">
          <dt>version</dt>
          <dd>{formatModuleVersion(entry)}</dd>
        </div>
        <div className="model-detail__row">
          <dt>installed_version</dt>
          <dd>{entry.installed_version ?? '—'}</dd>
        </div>
        <div className="model-detail__row">
          <dt>state</dt>
          <dd>
            <StateBadge state={entry.state} />
          </dd>
        </div>
        <div className="model-detail__row">
          <dt>depends</dt>
          <dd>{formatDependencies(entry.depends)}</dd>
        </div>
        <div className="model-detail__row">
          <dt>discoverable</dt>
          <dd>{formatBoolean(entry.discoverable)}</dd>
        </div>
        <div className="model-detail__row">
          <dt>is_enabled</dt>
          <dd>{formatBoolean(entry.is_enabled)}</dd>
        </div>
      </dl>
    </section>
  )
}
