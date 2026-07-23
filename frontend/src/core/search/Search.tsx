import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Modal } from '../components/Modal'
import type { DomainContext } from '../domain/matchesDomain'
import { matchesDomain } from '../domain/matchesDomain'
import { fieldLabel, useModelFields } from '../fields'
import { FieldCell } from '../fields/FieldCell'
import { parseRelationalRef } from '../fields/parseValues'
import type { RelationalRef } from '../fields/types'
import { useListPageForModel } from '../PagePathsContext'
import type { ModelRecord } from '../types'
import { useSearch } from './useSearch'

export interface SearchProps {
  model: string
  excludeIds?: number[]
  domain?: unknown[]
  domainContext?: DomainContext
  multi?: boolean
  onSelect: (records: RelationalRef[]) => void
  onClose: () => void
  onCreateNew?: () => void
}

function rowToRelationalRef(row: ModelRecord, columns: string[]): RelationalRef {
  const id = Number(row.id)
  for (const column of columns) {
    const value = row[column]
    if (typeof value === 'string' && value.trim()) {
      return { id, display_name: value }
    }
    const ref = parseRelationalRef(value)
    if (ref) {
      return ref
    }
  }
  return { id, display_name: `#${id}` }
}

export function Search({
  model,
  excludeIds = [],
  domain,
  domainContext,
  multi = true,
  onSelect,
  onClose,
  onCreateNew,
}: SearchProps) {
  const { t } = useTranslation()
  const listPage = useListPageForModel(model)
  const [query, setQuery] = useState('')
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const { rows, loading, error, columns } = useSearch(model, query)
  const { fieldsByName } = useModelFields(model)

  const excludeSet = useMemo(() => new Set(excludeIds), [excludeIds])

  const visibleRows = useMemo(
    () =>
      rows.filter(
        (row) =>
          !excludeSet.has(Number(row.id)) &&
          matchesDomain(row, domain, domainContext),
      ),
    [domain, domainContext, excludeSet, rows],
  )

  const selectedSet = useMemo(() => new Set(selectedIds), [selectedIds])

  function toggleRow(row: ModelRecord) {
    const id = Number(row.id)
    if (Number.isNaN(id)) {
      return
    }

    if (!multi) {
      setSelectedIds([id])
      return
    }

    setSelectedIds((current) =>
      current.includes(id) ? current.filter((existingId) => existingId !== id) : [...current, id],
    )
  }

  function handleRowActivate(row: ModelRecord) {
    if (!multi) {
      onSelect([rowToRelationalRef(row, columns)])
      return
    }
    toggleRow(row)
  }

  function handleConfirm() {
    const selectedRows = visibleRows.filter((row) => selectedSet.has(Number(row.id)))
    onSelect(selectedRows.map((row) => rowToRelationalRef(row, columns)))
  }

  const title = listPage?.name ?? model

  return (
    <Modal
      title={t('search.title', { title })}
      onClose={onClose}
      footer={
        <div className="search__actions">
          {onCreateNew ? (
            <button type="button" className="search__create" onClick={onCreateNew}>
              {t('actions.createNew')}
            </button>
          ) : null}
          <div className="search__actions-main">
            <button type="button" onClick={onClose}>
              {t('actions.cancel')}
            </button>
            <button
              type="button"
              className="search__confirm"
              disabled={selectedIds.length === 0}
              onClick={handleConfirm}
            >
              {t('actions.confirm')}
            </button>
          </div>
        </div>
      }
    >
      <div className="search">
        <input
          className="search__input field-input"
          type="search"
          placeholder={t('search.placeholder')}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          autoFocus
        />
        {loading ? <p className="search__status">{t('status.loading')}</p> : null}
        {error ? <p className="search__status search__status--error">{error}</p> : null}
        {!loading && !error && visibleRows.length === 0 ? (
          <p className="search__status">{t('status.noRecords')}</p>
        ) : null}
        {visibleRows.length > 0 ? (
          <div className="search__results">
            <table className="search__table model-table">
              <thead>
                <tr>
                  <th className="search__select-heading" aria-label={t('search.select')} />
                  {columns.map((column) => (
                    <th key={column}>{fieldLabel(column, fieldsByName)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visibleRows.map((row) => {
                  const id = Number(row.id)
                  const checked = selectedSet.has(id)
                  return (
                    <tr
                      key={String(row.id ?? JSON.stringify(row))}
                      className={[
                        checked ? 'search__row--selected' : undefined,
                        !multi ? 'search__row--clickable' : undefined,
                      ]
                        .filter(Boolean)
                        .join(' ')}
                      onClick={() => handleRowActivate(row)}
                    >
                      <td className="search__select-cell">
                        <input
                          type={multi ? 'checkbox' : 'radio'}
                          checked={checked}
                          readOnly
                          aria-label={t('search.selectRecord', { id })}
                          onClick={(event) => {
                            event.stopPropagation()
                            handleRowActivate(row)
                          }}
                        />
                      </td>
                      {columns.map((column) => (
                        <td key={column}>
                          <FieldCell
                            fieldName={column}
                            value={row[column]}
                            mode="list"
                            fieldsByName={fieldsByName}
                            fieldSpecs={listPage?.field_specs}
                          />
                        </td>
                      ))}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </Modal>
  )
}
