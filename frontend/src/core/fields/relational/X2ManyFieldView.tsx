import { useMemo, useState } from 'react'
import { matchesDomain } from '../../domain/matchesDomain'
import { useListColumns } from '../../listColumns'
import { useDetailPathForModel, useListPageForModel } from '../../PagePathsContext'
import { hasListSearch } from '../../search/domain'
import { DomainSearchButton } from '../../search/DomainSearch'
import { useModel } from '../../ModelContext'
import { useModelFields } from '../useModelFields'
import { parseX2ManyValue } from '../parseValues'
import type { FieldSnippetProps } from '../types'
import { resolveX2ManyColumns } from './resolveX2ManyColumns'
import { resolveX2ManyDisplayMode } from './resolveX2ManyDisplayMode'
import { resolveX2ManyEditMode } from './resolveX2ManyEditMode'
import { useX2ManyRecords } from './useX2ManyRecords'
import { useX2ManyRows } from './useX2ManyRows'
import { X2ManyBadges } from './X2ManyBadges'
import { X2ManyEditable } from './X2ManyEditable'
import { X2ManyRecordsTable } from './X2ManyRecordsTable'

export interface X2ManyFieldViewProps extends FieldSnippetProps {
  fieldType: 'one2many' | 'many2many'
}

export function X2ManyFieldView({
  fieldType,
  field,
  value,
  mode,
  widget,
  options,
  domain,
  domainContext,
  onChange,
}: X2ManyFieldViewProps) {
  const modelName = field.related_model
  const { id: parentModelName } = useModel()
  const detailPath = useDetailPathForModel(modelName)
  const listPage = useListPageForModel(modelName)
  const editMode = resolveX2ManyEditMode(field, mode, onChange, options)
  const displayMode = resolveX2ManyDisplayMode(fieldType, widget, mode)
  const { fieldsByName, loading: fieldsLoading } = useModelFields(modelName ?? undefined)
  const parsed = parseX2ManyValue(value)
  const fallbackColumns = useMemo(
    () => resolveX2ManyColumns(listPage?.fields, [...fieldsByName.values()], parentModelName),
    [fieldsByName, listPage?.fields, parentModelName],
  )
  const columnControls = useListColumns(
    listPage?.type === 'list' ? listPage.page_id : undefined,
    modelName ?? undefined,
    fallbackColumns,
  )
  const columns = columnControls.visibleColumns
  const [listDomain, setListDomain] = useState<unknown[]>([])
  const { rows, loading: rowsLoading, error: rowsError } = useX2ManyRows(
    displayMode === 'list' ? modelName : null,
    value,
    columns,
  )
  const {
    records,
    loading: recordsLoading,
    error: recordsError,
  } = useX2ManyRecords(displayMode === 'badge' ? modelName : null, value)
  const filteredRows = useMemo(
    () => rows.filter((row) => matchesDomain(row, listDomain)),
    [listDomain, rows],
  )

  if ((editMode === 'full' || editMode === 'link') && modelName) {
    return (
      <X2ManyEditable
        fieldType={fieldType}
        field={field}
        widget={widget}
        value={value}
        onChange={onChange!}
        editMode={editMode}
        domain={domain}
        domainContext={domainContext}
      />
    )
  }

  if (!parsed || parsed.count === 0) {
    return <span className="field-empty">—</span>
  }

  if (displayMode === 'badge') {
    const loading = recordsLoading
    const error = recordsError

    return (
      <div className="field-x2many">
        {loading ? <span className="field-x2many__status">Loading…</span> : null}
        {error ? (
          <span className="field-x2many__status field-x2many__status--error">{error}</span>
        ) : null}
        <X2ManyBadges records={records} detailPath={detailPath} readonly modalTitle={field.string} />
      </div>
    )
  }

  return (
    <div className="field-x2many">
      {rowsLoading || fieldsLoading ? (
        <span className="field-x2many__status">Loading…</span>
      ) : null}
      {rowsError ? (
        <span className="field-x2many__status field-x2many__status--error">{rowsError}</span>
      ) : null}
      <X2ManyRecordsTable
        rows={filteredRows}
        columns={columns}
        fieldsByName={fieldsByName}
        fieldSpecs={listPage?.field_specs}
        mode={mode === 'list' ? 'list' : 'detail'}
        detailPath={detailPath}
        columnControls={columnControls}
        filterActive={listDomain.length > 0}
        headerActions={
          hasListSearch(listPage) ? (
            <DomainSearchButton page={listPage} domain={listDomain} onChange={setListDomain} />
          ) : undefined
        }
      />
    </div>
  )
}
