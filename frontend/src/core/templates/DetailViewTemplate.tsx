import { pageTitle, useModuleName } from '../ModuleContext'
import { FieldCell, fieldLabel, useModelFields } from '../fields'
import { ActionBar } from './ActionBar'
import { ViewPageLayout } from './ViewPageLayout'
import type { DetailViewTemplateProps } from './types'

export function DetailViewTemplate({
  page,
  record,
  recordId,
  columns,
  listPath,
  loading = false,
  error = null,
  onRefresh,
  children,
  actionBar,
}: DetailViewTemplateProps) {
  const moduleName = useModuleName()
  const title = pageTitle(moduleName, page.name ?? page.page_id)
  const { fieldsByName } = useModelFields(page.model)
  const fieldSpecs = page.field_specs

  if (loading) {
    return <p className="page-status">Loading…</p>
  }

  if (error) {
    return <p className="page-status page-status--error">{error}</p>
  }

  const resolvedActionBar =
    actionBar ??
    (onRefresh ? (
      <ActionBar
        actions={page.actions}
        placement="toolbar"
        onRefresh={onRefresh}
      />
    ) : null)

  return (
    <ViewPageLayout
      title={title}
      backLink={{ to: listPath }}
      actionBar={resolvedActionBar}
    >
      <dl className="model-detail">
        <div className="model-detail__row">
          <dt>id</dt>
          <dd>{String(record.id ?? recordId ?? '')}</dd>
        </div>
        {columns.map((field) => (
          <div key={field} className="model-detail__row">
            <dt>{fieldLabel(field, fieldsByName)}</dt>
            <dd>
              <FieldCell
                fieldName={field}
                value={record[field]}
                mode="detail"
                fieldsByName={fieldsByName}
                fieldSpecs={fieldSpecs}
              />
            </dd>
          </div>
        ))}
      </dl>
      {children}
    </ViewPageLayout>
  )
}
