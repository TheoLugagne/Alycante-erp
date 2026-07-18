import { useCallback } from 'react'
import { pageTitle, useModel } from '../ModelContext'
import { useModule } from '../ModuleContext'
import { ActionBar } from './ActionBar'
import { ViewPageLayout } from './ViewPageLayout'
import type { FormViewTemplateProps } from './types'

const DEFAULT_DELETE_CONFIRM = 'Are you sure you want to delete?'

function hasDeleteAction(actions: FormViewTemplateProps['page']['actions']): boolean {
  return actions?.some((action) => action.id === 'delete') ?? false
}

export function FormViewTemplate({
  page,
  listPath,
  loading = false,
  error = null,
  onSave,
  onCancel,
  saving = false,
  deleteEnabled = true,
  onDelete,
  deleting = false,
  children,
  actionBar,
}: FormViewTemplateProps) {
  const { name: modelName } = useModel()
  const { name: moduleName } = useModule()

  const handleDelete = useCallback(async () => {
    if (!window.confirm(DEFAULT_DELETE_CONFIRM)) {
      return
    }
    await onDelete?.()
  }, [onDelete])

  if (loading) {
    return <p className="page-status">Loading…</p>
  }

  const hasExplicitActions = (page.actions?.length ?? 0) > 0
  const showDefaultDelete =
    deleteEnabled && onDelete != null && !hasDeleteAction(page.actions)
  const showActionBar = hasExplicitActions

  const resolvedActionBar =
    actionBar ??
    (showActionBar ? (
      <ActionBar actions={page.actions ?? []} placement="toolbar" disabled={saving || deleting} />
    ) : null)

  const showFormActions =
    onSave != null ||
    (onCancel != null && listPath != null) ||
    showDefaultDelete
  const formActionsDisabled = saving || deleting

  return (
    <ViewPageLayout
      moduleTitle={moduleName ?? ''}
      title={pageTitle({ name: modelName ?? page.name ?? page.page_id })}
      backLink={listPath ? { to: listPath } : undefined}
      actionBar={resolvedActionBar}
      status={
        error ? <p className="page-status page-status--error">{error}</p> : undefined
      }
    >
      <form
        className="model-form"
        onSubmit={(event) => {
          event.preventDefault()
          onSave?.()
        }}
      >
        {children}
        {showFormActions && (
          <div className="form-actions" role="group" aria-label="Form actions">
            {showDefaultDelete && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--danger"
                disabled={formActionsDisabled}
                onClick={() => void handleDelete()}
              >
                {deleting ? 'Deleting…' : 'Delete'}
              </button>
            )}
            {onCancel && listPath && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--secondary"
                disabled={formActionsDisabled}
                onClick={onCancel}
              >
                Cancel
              </button>
            )}
            {onSave && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--primary"
                disabled={formActionsDisabled}
                onClick={onSave}
              >
                {saving ? 'Saving…' : 'Save'}
              </button>
            )}
          </div>
        )}
      </form>
    </ViewPageLayout>
  )
}
