import { Link } from 'react-router-dom'
import { FieldCell, fieldLabel, useModelFields } from '../fields'
import { createPathForListPage } from '../formValues'
import { useModule } from '../ModuleContext'
import { useModel } from '../ModelContext'
import { useCreatePathForModel } from '../PagePathsContext'
import { ActionBar } from './ActionBar'
import { ViewPageLayout } from './ViewPageLayout'
import type { ListViewTemplateProps } from './types'

function detailUrlForRow(detailPath: string, recordId: unknown): string | null {
  if (recordId == null) {
    return null
  }
  return detailPath.replace(':id', String(recordId))
}

export function ListViewTemplate({
  page,
  rows,
  columns,
  loading = false,
  refreshing = false,
  error = null,
  onRefresh,
  detailPath,
  children,
  actionBar,
}: ListViewTemplateProps) {
  const { name: moduleName } = useModule()
  const { name: modelName } = useModel()
  const resolvedDetailPath = detailPath ?? `${page.path}/:id`
  const { fieldsByName } = useModelFields(page.model)
  const fieldSpecs = page.field_specs
  const createPathFromRegistry = useCreatePathForModel(page.model)
  const createPath = createPathForListPage(page, createPathFromRegistry)
  const createEnabled = page.create !== false
  const hasExplicitCreateAction =
    page.actions?.some((action) => action.id === 'create') ?? false
  const showDefaultCreate =
    createEnabled && page.model != null && createPath != null && !hasExplicitCreateAction
  const showActionBar = onRefresh != null || showDefaultCreate

  if (loading) {
    return <p className="page-status">Loading…</p>
  }

  if (error && rows.length === 0) {
    return <p className="page-status page-status--error">{error}</p>
  }

  const resolvedActionBar =
    actionBar ??
    (showActionBar ? (
      <ActionBar
        actions={page.actions ?? []}
        placement="toolbar"
        createPath={createPath}
        createEnabled={createEnabled}
        onRefresh={onRefresh}
        refreshing={refreshing}
      />
    ) : null)

  return (
    <ViewPageLayout
      moduleTitle={moduleName ?? ''}
      title={modelName ?? page.name ?? page.page_id}
      actionBar={resolvedActionBar}
      status={
        error ? <p className="page-status page-status--error">{error}</p> : undefined
      }
    >
      {rows.length === 0 ? (
        <p className="page-status">No records found.</p>
      ) : (
        <div className="model-table-wrap">
          <table className="model-table">
            <thead>
              <tr>
                <th>id</th>
                {columns.map((field) => (
                  <th key={field}>{fieldLabel(field, fieldsByName)}</th>
                ))}
                <th className="model-table__actions-heading" aria-label="Row actions" />
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const recordId = row.id
                const detailUrl = detailUrlForRow(resolvedDetailPath, recordId)

                return (
                  <tr key={String(recordId ?? JSON.stringify(row))}>
                    <td>
                      {detailUrl ? (
                        <Link to={detailUrl} state={{ record: row }}>
                          {recordId}
                        </Link>
                      ) : (
                        recordId
                      )}
                    </td>
                    {columns.map((field) => (
                      <td key={field}>
                        <FieldCell
                          fieldName={field}
                          value={row[field]}
                          mode="list"
                          fieldsByName={fieldsByName}
                          fieldSpecs={fieldSpecs}
                        />
                      </td>
                    ))}
                    <td className="model-table__actions-cell" />
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {children}
    </ViewPageLayout>
  )
}
