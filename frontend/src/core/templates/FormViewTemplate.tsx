import { pageTitle, useModuleName } from '../ModuleContext'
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
  const moduleName = useModuleName()
  const title = pageTitle(moduleName, page.name ?? page.page_id)

  if (loading) {
    return <p className="page-status">Loading…</p>
  }

  const defaultActionBar = (
    <div className="action-bar action-bar--form" role="toolbar" aria-label="Form actions">
      {onCancel && listPath && (
        <button
          type="button"
          className="action-bar__btn action-bar__btn--secondary"
          disabled={saving}
          onClick={onCancel}
        >
          Cancel
        </button>
      )}
      {onSave && (
        <button
          type="button"
          className="action-bar__btn action-bar__btn--primary"
          disabled={saving}
          onClick={onSave}
        >
          {saving ? 'Saving…' : 'Save'}
        </button>
      )}
    </div>
  )

  const resolvedActionBar =
    actionBar ??
    (page.actions && page.actions.length > 0 ? (
      <ActionBar actions={page.actions} placement="toolbar" disabled={saving} />
    ) : (
      defaultActionBar
    ))

  return (
    <ViewPageLayout
      title={title}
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
      </form>
    </ViewPageLayout>
  )
}
