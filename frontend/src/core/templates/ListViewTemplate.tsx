import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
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

function rowIdsFromRows(rows: ListViewTemplateProps['rows']): number[] {
  return rows
    .map((row) => Number(row.id))
    .filter((id) => !Number.isNaN(id))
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
  selectable = false,
  selectedIds = [],
  onToggleRow,
  onToggleAll,
  onDelete,
  deleting = false,
  children,
  actionBar,
}: ListViewTemplateProps) {
  const { t } = useTranslation()
  const { name: moduleName } = useModule()
  const { name: modelName } = useModel()
  const resolvedDetailPath = detailPath ?? `${page.path}/:id`
  const { fieldsByName } = useModelFields(page.model)
  const fieldSpecs = page.field_specs
  const createPathFromRegistry = useCreatePathForModel(page.model)
  const createPath = createPathForListPage(page, createPathFromRegistry)
  const createEnabled = page.create !== false
  const deleteEnabled = page.delete !== false
  const hasExplicitCreateAction =
    page.actions?.some((action) => action.id === 'create') ?? false
  const showDefaultCreate =
    createEnabled && page.model != null && createPath != null && !hasExplicitCreateAction
  const showActionBar =
    onRefresh != null || showDefaultCreate || (deleteEnabled && onDelete != null)

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds])
  const allRowIds = useMemo(() => rowIdsFromRows(rows), [rows])
  const allSelected =
    allRowIds.length > 0 && allRowIds.every((id) => selectedSet.has(id))

  if (loading) {
    return <p className="page-status">{t('status.loading')}</p>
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
        deleteEnabled={deleteEnabled}
        onRefresh={onRefresh}
        refreshing={refreshing}
        onDelete={onDelete}
        deleting={deleting}
        selectedCount={selectedIds.length}
        deleteRequiresSelection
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
        <p className="page-status">{t('status.noRecords')}</p>
      ) : (
        <div className="model-table-wrap">
          <table className={`model-table${selectable ? ' model-table--selectable' : ''}`}>
            <thead>
              <tr>
                {selectable ? (
                  <th className="model-table__select-heading" aria-label={t('search.selectAll')}>
                    <input
                      type="checkbox"
                      checked={allSelected}
                      readOnly
                      aria-label={t('search.selectAllRows')}
                      onClick={(event) => {
                        event.stopPropagation()
                        onToggleAll?.()
                      }}
                    />
                  </th>
                ) : null}
                <th className="model-table__id-heading">{t('table.id')}</th>
                {columns.map((field) => (
                  <th key={field}>{fieldLabel(field, fieldsByName)}</th>
                ))}
                <th className="model-table__actions-heading" aria-label={t('actions.rowActions')} />
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const recordId = row.id
                const numericId = Number(recordId)
                const checked = !Number.isNaN(numericId) && selectedSet.has(numericId)
                const detailUrl = detailUrlForRow(resolvedDetailPath, recordId)

                return (
                  <tr
                    key={String(recordId ?? JSON.stringify(row))}
                    className={checked ? 'model-table__row--selected' : undefined}
                    onClick={
                      selectable
                        ? () => {
                            onToggleRow?.(row)
                          }
                        : undefined
                    }
                  >
                    {selectable ? (
                      <td className="model-table__select-cell">
                        <input
                          type="checkbox"
                          checked={checked}
                          readOnly
                          aria-label={t('search.selectRecord', { id: recordId })}
                        />
                      </td>
                    ) : null}
                    <td className="model-table__id-cell">
                      {detailUrl ? (
                        <Link
                          to={detailUrl}
                          state={{ record: row }}
                          onClick={(event) => event.stopPropagation()}
                        >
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
