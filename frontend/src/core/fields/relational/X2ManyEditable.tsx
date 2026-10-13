import { useCallback, useMemo, useState } from 'react'
import { useOptionalAuth } from '../../AuthContext'
import { fetchModelRecordsRead } from '../../api'
import { applyX2ManyRowFieldChange, mergeNestedDomainContext, parentValuesAsMany2One } from '../../formValues'
import { useOptionalModelFormContext } from '../../ModelFormPage'
import { useModel } from '../../ModelContext'
import { matchesDomain } from '../../domain/matchesDomain'
import { useListColumns } from '../../listColumns'
import { useDetailPathForModel, useListPageForModel } from '../../PagePathsContext'
import { hasListSearch } from '../../search/domain'
import { DomainSearchButton } from '../../search/DomainSearch'
import { Search } from '../../search/Search'
import { parseRelationalRef, parseX2ManyValue } from '../parseValues'
import { useModelFields } from '../useModelFields'
import type { FieldMeta, RelationalRef, X2ManyRecord } from '../types'
import type { ModelRecord } from '../../types'
import { resolveX2ManyColumns } from './resolveX2ManyColumns'
import { resolveX2ManyDisplayMode } from './resolveX2ManyDisplayMode'
import { useX2ManyRecords } from './useX2ManyRecords'
import { useX2ManyRows } from './useX2ManyRows'
import { X2ManyBadges } from './X2ManyBadges'
import { X2ManyRecordsTable } from './X2ManyRecordsTable'
import {
  buildX2ManyValueFromRecords,
  createEmptyX2ManyRecord,
  findInverseFieldName,
  nextTempX2ManyRecordId,
  recordsForX2ManyCellEdit,
} from './x2manyRecordUtils'

export interface X2ManyEditableProps {
  fieldType: 'one2many' | 'many2many'
  field: FieldMeta
  widget?: string
  value: unknown
  onChange: (value: unknown) => void
  editMode: 'full' | 'link'
  domain?: unknown[]
  domainContext?: ModelRecord
}

function recordsFromValue(value: unknown): X2ManyRecord[] {
  const parsed = parseX2ManyValue(value)
  if (!parsed) {
    return []
  }
  if (parsed.records?.length) {
    return parsed.records
  }
  return parsed.ids.map((id) => ({ id, display_name: `#${id}` }))
}

export function X2ManyEditable({
  fieldType,
  field,
  widget,
  value,
  onChange,
  editMode,
  domain,
  domainContext: domainContextProp,
}: X2ManyEditableProps) {
  const modelName = field.related_model!
  const currentUser = useOptionalAuth()?.user ?? null
  const { id: parentModelName } = useModel()
  const formContext = useOptionalModelFormContext()
  const domainContext = domainContextProp ?? formContext?.values
  const detailPath = useDetailPathForModel(modelName)
  const listPage = useListPageForModel(modelName)
  const { fieldsByName, loading: fieldsLoading } = useModelFields(modelName)
  const fallbackColumns = useMemo(
    () => resolveX2ManyColumns(listPage?.fields, [...fieldsByName.values()], parentModelName),
    [fieldsByName, listPage?.fields, parentModelName],
  )
  const columnControls = useListColumns(
    listPage?.type === 'list' ? listPage.page_id : undefined,
    modelName,
    fallbackColumns,
  )
  const columns = columnControls.visibleColumns
  const inverseFieldName = useMemo(
    () => findInverseFieldName(fieldsByName, parentModelName),
    [fieldsByName, parentModelName],
  )
  const displayMode = resolveX2ManyDisplayMode(fieldType, widget, 'edit')
  const isLinkMode = editMode === 'link'
  const showAsBadges = isLinkMode && displayMode === 'badge'
  const showAsTable = !showAsBadges

  const { rows, loading: rowsLoading, error: rowsError } = useX2ManyRows(
    showAsTable ? modelName : null,
    value,
    columns,
  )
  const {
    records: badgeRecords,
    loading: recordsLoading,
    error: recordsError,
  } = useX2ManyRecords(showAsBadges ? modelName : null, value)

  const tableRows = useMemo(
    () => recordsForX2ManyCellEdit(rows, value),
    [rows, value],
  )
  const workingRecords = showAsTable ? tableRows : recordsFromValue(value)
  const loading = showAsTable ? rowsLoading || fieldsLoading : recordsLoading
  const error = showAsTable ? rowsError : recordsError
  const [searchOpen, setSearchOpen] = useState(false)
  const [listDomain, setListDomain] = useState<unknown[]>([])
  const filteredTableRows = useMemo(
    () => tableRows.filter((row) => matchesDomain(row, listDomain)),
    [listDomain, tableRows],
  )

  const handleRemove = useCallback(
    (id: number) => {
      const nextRecords = workingRecords.filter((record) => record.id !== id)
      onChange(buildX2ManyValueFromRecords(nextRecords))
    },
    [onChange, workingRecords],
  )

  const handleCellChange = useCallback(
    (recordId: number, fieldName: string, fieldValue: unknown) => {
      if (formContext) {
        const draft = formContext.getDraftValues()
        const nextDraft = applyX2ManyRowFieldChange(
          draft,
          field.name,
          recordId,
          fieldName,
          fieldValue,
        )
        formContext.setFieldValue(field.name, nextDraft[field.name])
        return
      }

      const nextRecords = workingRecords.map((record) =>
        record.id === recordId ? { ...record, [fieldName]: fieldValue } : record,
      )
      onChange(buildX2ManyValueFromRecords(nextRecords))
    },
    [field.name, formContext, onChange, workingRecords],
  )

  const handleSelect = useCallback(
    async (selected: RelationalRef[]) => {
      const existingIds = new Set(workingRecords.map((record) => record.id))
      const mergedRecords = [...workingRecords]
      const newIds: number[] = []

      for (const record of selected) {
        if (!existingIds.has(record.id)) {
          newIds.push(record.id)
        }
      }

      if (newIds.length > 0) {
        const fetched = await fetchModelRecordsRead(
          modelName,
          newIds,
          showAsTable ? columns : [],
        )
        const byId = new Map(fetched.map((record) => [record.id, record]))
        for (const id of newIds) {
          mergedRecords.push(byId.get(id) ?? { id, display_name: `#${id}` })
        }
      }

      onChange(buildX2ManyValueFromRecords(mergedRecords))
      setSearchOpen(false)
    },
    [columns, modelName, onChange, showAsTable, workingRecords],
  )

  const handleAddRow = useCallback(() => {
    setSearchOpen(false)
    const tempId = nextTempX2ManyRecordId(workingRecords)
    const draft = createEmptyX2ManyRecord(tempId, columns, fieldsByName)
    if (
      currentUser &&
      fieldsByName.has('user_id') &&
      parseRelationalRef(draft.user_id) == null
    ) {
      draft.user_id = {
        id: currentUser.id,
        display_name: (currentUser.name ?? '').trim() || currentUser.email,
      }
    }
    const parentRef = parentValuesAsMany2One(formContext?.values)
    if (inverseFieldName && parentRef && (draft[inverseFieldName] == null || draft[inverseFieldName] === '')) {
      draft[inverseFieldName] = parentRef
    }
    onChange(buildX2ManyValueFromRecords([...workingRecords, draft]))
  }, [columns, currentUser, fieldsByName, formContext?.values, inverseFieldName, onChange, workingRecords])

  return (
    <div className="field-x2many-editable">
      {loading ? <span className="field-x2many-editable__status">Loading…</span> : null}
      {error ? (
        <span className="field-x2many-editable__status field-x2many-editable__status--error">
          {error}
        </span>
      ) : null}
      {showAsTable ? (
        <X2ManyRecordsTable
          rows={filteredTableRows}
          columns={columns}
          fieldsByName={fieldsByName}
          fieldSpecs={listPage?.field_specs}
          x2ManyFieldName={field.name}
          mode={isLinkMode ? 'detail' : 'edit'}
          domainContextForRow={(row) =>
            mergeNestedDomainContext(formContext?.values, row, inverseFieldName)
          }
          onCellChange={isLinkMode ? undefined : handleCellChange}
          onRemove={handleRemove}
          detailPath={detailPath}
          columnControls={columnControls}
          filterActive={listDomain.length > 0}
          headerActions={
            hasListSearch(listPage) ? (
              <DomainSearchButton page={listPage} domain={listDomain} onChange={setListDomain} />
            ) : undefined
          }
        />
      ) : (
        <X2ManyBadges
          records={badgeRecords}
          detailPath={detailPath}
          readonly={false}
          onRemove={handleRemove}
          modalTitle={field.string}
        />
      )}
      <div className="field-x2many-editable__toolbar">
        <button type="button" onClick={() => setSearchOpen(true)}>
          Add existing
        </button>
        {fieldType === 'one2many' ? (
          <button type="button" onClick={handleAddRow}>
            Add row
          </button>
        ) : null}
      </div>
      {searchOpen ? (
        <Search
          model={modelName}
          excludeIds={workingRecords.filter((record) => record.id > 0).map((record) => record.id)}
          domain={domain}
          domainContext={domainContext}
          multi
          onSelect={(selected) => {
            void handleSelect(selected)
          }}
          onClose={() => setSearchOpen(false)}
          onCreateNew={fieldType === 'one2many' ? handleAddRow : undefined}
        />
      ) : null}
    </div>
  )
}
