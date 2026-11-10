import { useCallback, useState } from 'react'
import { localeFetchInit } from '@/core/dedupedFetch'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { resolveActionApi } from './actionUrl'
import type { ActionBarProps, ActionDefinition } from './types'

function isVisible(action: ActionDefinition, selectedCount: number): boolean {
  const visibility = action.visible ?? 'always'
  if (visibility === 'always') {
    return true
  }
  if (visibility === 'single') {
    return selectedCount === 1
  }
  if (visibility === 'selected') {
    return selectedCount >= 1
  }
  return selectedCount > 1
}

function matchesPlacement(
  action: ActionDefinition,
  placement: ActionBarProps['placement'],
): boolean {
  const actionPlacement = action.placement ?? 'toolbar'
  return actionPlacement === placement
}

function hasRefreshAction(actions: ActionDefinition[]): boolean {
  return actions.some((action) => action.id === 'refresh' || action.type === 'refresh')
}

function hasCreateAction(actions: ActionDefinition[]): boolean {
  return actions.some((action) => action.id === 'create')
}

function hasDeleteAction(actions: ActionDefinition[]): boolean {
  return actions.some((action) => action.id === 'delete')
}

async function actionErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { error?: unknown }
    if (typeof payload.error === 'string' && payload.error.trim()) {
      return payload.error
    }
  } catch {
    // Response body is not JSON.
  }
  return `${response.status} ${response.statusText}`
}

export function ActionBar({
  actions = [],
  placement = 'toolbar',
  createPath,
  createEnabled = true,
  deleteEnabled = true,
  onRefresh,
  onDelete,
  onCustomAction,
  selectedCount = 0,
  selectedIds = [],
  refreshing = false,
  deleting = false,
  deleteRequiresSelection = false,
  disabled = false,
  viewModes,
  activeViewMode,
  onViewModeChange,
}: ActionBarProps) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [pendingActionId, setPendingActionId] = useState<string | null>(null)

  const visibleActions = actions.filter(
    (action) => matchesPlacement(action, placement) && isVisible(action, selectedCount),
  )

  const showViewModes =
    placement === 'toolbar' &&
    viewModes != null &&
    viewModes.length > 1 &&
    activeViewMode != null &&
    onViewModeChange != null

  const showDefaultRefresh =
    placement === 'toolbar' && onRefresh != null && !hasRefreshAction(actions)

  const showDefaultCreate =
    placement === 'toolbar' &&
    createEnabled &&
    createPath != null &&
    !hasCreateAction(actions)

  const showDefaultDelete =
    placement === 'toolbar' &&
    deleteEnabled &&
    onDelete != null &&
    !hasDeleteAction(actions) &&
    (!deleteRequiresSelection || selectedCount >= 1)

  const handleDelete = useCallback(async () => {
    if (!window.confirm(t('confirm.delete'))) {
      return
    }
    await onDelete?.()
  }, [onDelete, t])

  const handleAction = useCallback(
    async (action: ActionDefinition) => {
      if (action.type === 'refresh') {
        onRefresh?.()
        return
      }

      if (action.type === 'navigate') {
        if (action.route) {
          navigate(action.route)
        }
        return
      }

      if (action.type === 'api') {
        if (!action.api) {
          return
        }
        if (action.confirm && !window.confirm(action.confirm)) {
          return
        }
        const api = resolveActionApi(action.api, selectedIds)
        if (api == null) {
          window.alert(t('status.actionFailed'))
          return
        }

        setPendingActionId(action.id)
        try {
          const response = await fetch(api, localeFetchInit({
            method: action.method ?? 'POST',
          }))
          if (!response.ok) {
            window.alert(await actionErrorMessage(response))
          }
          onRefresh?.()
        } catch (err) {
          const message = err instanceof Error ? err.message : t('status.actionFailed')
          window.alert(message)
        } finally {
          setPendingActionId(null)
        }
        return
      }

      onCustomAction?.(action)
    },
    [navigate, onCustomAction, onRefresh, selectedIds, t],
  )

  if (
    !showViewModes &&
    !showDefaultRefresh &&
    !showDefaultCreate &&
    !showDefaultDelete &&
    visibleActions.length === 0
  ) {
    return null
  }

  return (
    <div className="action-bar" role="toolbar" aria-label={t('actions.pageActions')}>
      {showViewModes ? (
        <div
          className="action-bar__view-modes"
          role="group"
          aria-label={t('viewMode.label')}
        >
          {viewModes.map((mode) => (
            <button
              key={mode.id}
              type="button"
              className={[
                'action-bar__btn',
                'action-bar__btn--view-mode',
                activeViewMode === mode.id ? 'action-bar__btn--view-mode-active' : '',
              ]
                .filter(Boolean)
                .join(' ')}
              aria-pressed={activeViewMode === mode.id}
              onClick={() => onViewModeChange(mode.id)}
            >
              {mode.label}
            </button>
          ))}
        </div>
      ) : null}

      {showDefaultCreate && (
        <Link
          to={createPath}
          className="action-bar__btn action-bar__btn--link action-bar__btn--primary"
        >
          {t('actions.create')}
        </Link>
      )}

      {showDefaultRefresh && (
        <button
          type="button"
          className="action-bar__btn"
          disabled={disabled || refreshing}
          onClick={() => onRefresh?.()}
        >
          {refreshing ? t('actions.refreshing') : t('actions.refresh')}
        </button>
      )}

      {visibleActions.map((action) => {
        const isPending = pendingActionId === action.id
        const isDisabled = disabled || isPending || (action.type === 'refresh' && refreshing)

        if (action.type === 'navigate' && action.route) {
          return (
            <Link
              key={action.id}
              to={action.route}
              className="action-bar__btn action-bar__btn--link"
            >
              {action.label}
            </Link>
          )
        }

        return (
          <button
            key={action.id}
            type="button"
            className="action-bar__btn"
            disabled={isDisabled}
            onClick={() => void handleAction(action)}
          >
            {isPending ? t('actions.working') : action.label}
          </button>
        )
      })}

      {showDefaultDelete && (
        <button
          type="button"
          className="action-bar__btn action-bar__btn--danger"
          disabled={disabled || deleting}
          onClick={() => void handleDelete()}
        >
          {deleting ? t('actions.deleting') : t('actions.delete')}
        </button>
      )}
    </div>
  )
}
