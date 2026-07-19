import { useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { pageTitle, useModel } from '../ModelContext'
import { useModule } from '../ModuleContext'
import { ActionBar } from './ActionBar'
import { ViewPageLayout } from './ViewPageLayout'
import type { FormViewTemplateProps } from './types'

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
  const { t } = useTranslation()
  const { name: modelName } = useModel()
  const { name: moduleName } = useModule()

  const handleDelete = useCallback(async () => {
    if (!window.confirm(t('confirm.delete'))) {
      return
    }
    await onDelete?.()
  }, [onDelete, t])

  if (loading) {
    return <p className="page-status">{t('status.loading')}</p>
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
          <div className="form-actions" role="group" aria-label={t('actions.formActions')}>
            {showDefaultDelete && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--danger"
                disabled={formActionsDisabled}
                onClick={() => void handleDelete()}
              >
                {deleting ? t('actions.deleting') : t('actions.delete')}
              </button>
            )}
            {onCancel && listPath && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--secondary"
                disabled={formActionsDisabled}
                onClick={onCancel}
              >
                {t('actions.cancel')}
              </button>
            )}
            {onSave && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--primary"
                disabled={formActionsDisabled}
                onClick={onSave}
              >
                {saving ? t('actions.saving') : t('actions.save')}
              </button>
            )}
          </div>
        )}
      </form>
    </ViewPageLayout>
  )
}
