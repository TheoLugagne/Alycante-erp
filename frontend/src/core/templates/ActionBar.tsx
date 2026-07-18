import { useCallback, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ActionBarProps, ActionDefinition } from './types'

function isVisible(action: ActionDefinition, selectedCount: number): boolean {
  const visibility = action.visible ?? 'always'
  if (visibility === 'always') {
    return true
  }
  if (visibility === 'single') {
    return selectedCount === 1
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

export function ActionBar({
  actions = [],
  placement = 'toolbar',
  createPath,
  createEnabled = true,
  onRefresh,
  onCustomAction,
  selectedCount = 0,
  refreshing = false,
  disabled = false,
}: ActionBarProps) {
  const navigate = useNavigate()
  const [pendingActionId, setPendingActionId] = useState<string | null>(null)

  const visibleActions = actions.filter(
    (action) => matchesPlacement(action, placement) && isVisible(action, selectedCount),
  )

  const showDefaultRefresh =
    placement === 'toolbar' && onRefresh != null && !hasRefreshAction(actions)

  const showDefaultCreate =
    placement === 'toolbar' &&
    createEnabled &&
    createPath != null &&
    !hasCreateAction(actions)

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

        setPendingActionId(action.id)
        try {
          const response = await fetch(action.api, {
            method: action.method ?? 'POST',
          })
          if (!response.ok) {
            throw new Error(`${response.status} ${response.statusText}`)
          }
          onRefresh?.()
        } catch (err) {
          const message = err instanceof Error ? err.message : 'Action failed.'
          window.alert(message)
        } finally {
          setPendingActionId(null)
        }
        return
      }

      onCustomAction?.(action)
    },
    [navigate, onCustomAction, onRefresh],
  )

  if (!showDefaultRefresh && !showDefaultCreate && visibleActions.length === 0) {
    return null
  }

  return (
    <div className="action-bar" role="toolbar" aria-label="Page actions">
      {showDefaultCreate && (
        <Link
          to={createPath}
          className="action-bar__btn action-bar__btn--link action-bar__btn--primary"
        >
          Create
        </Link>
      )}

      {showDefaultRefresh && (
        <button
          type="button"
          className="action-bar__btn"
          disabled={disabled || refreshing}
          onClick={() => onRefresh?.()}
        >
          {refreshing ? 'Refreshing…' : 'Refresh'}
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
            {isPending ? 'Working…' : action.label}
          </button>
        )
      })}
    </div>
  )
}
