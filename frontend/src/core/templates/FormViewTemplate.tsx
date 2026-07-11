import { pageTitle, useModel } from '../ModelContext'
import { useModule } from '../ModuleContext'
import { ActionBar } from './ActionBar'
import { ViewPageLayout } from './ViewPageLayout'
import type { FormViewTemplateProps } from './types'

export function FormViewTemplate({
  page,
  listPath,
  loading = false,
  error = null,
  onSave,
  onCancel,
  saving = false,
  children,
  actionBar,
}: FormViewTemplateProps) {
  const { name: modelName } = useModel()
  const { name: moduleName } = useModule()

  if (loading) {
    return <p className="page-status">Loading…</p>
  }

  const resolvedActionBar =
    actionBar ??
    (page.actions && page.actions.length > 0 ? (
      <ActionBar actions={page.actions} placement="toolbar" disabled={saving} />
    ) : null)

  const showFormActions = onSave != null || (onCancel != null && listPath != null)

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
            {onCancel && listPath && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--secondary"
                disabled={saving}
                onClick={onCancel}
              >
                Cancel
              </button>
            )}
            {onSave && (
              <button
                type="button"
                className="form-actions__btn form-actions__btn--primary"
                disabled={saving}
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
