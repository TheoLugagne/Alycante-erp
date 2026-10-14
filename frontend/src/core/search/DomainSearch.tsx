import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Modal } from '../components/Modal'
import { FieldValue, fieldLabel, useModelFields } from '../fields'
import type { FieldMeta } from '../fields/types'
import type { PageDefinition } from '../types'
import {
  appendQuickSearch,
  conditionsFromDomain,
  DOMAIN_OPERATORS,
  hasListSearch,
  rowsToDomain,
  storedConditionValue,
  type ConditionDraft,
  type DomainConnector,
} from './domain'
import {
  isStatusField,
  searchValueDomain,
  statusChipLabel,
  statusIdsFromDomain,
  statusPickerValue,
} from './searchValueDomain'
import { useStatusNames } from './useStatusNames'

export interface DomainSearchProps {
  page: PageDefinition
  domain: unknown[]
  onChange: (domain: unknown[]) => void
  pinnedFilters?: boolean
}

interface ConditionRow extends ConditionDraft {
  key: string
}

let nextConditionKey = 0

function conditionKey(): string {
  nextConditionKey += 1
  return `condition-${nextConditionKey}`
}

function blankRow(searchConfig: Record<string, string>, connector: DomainConnector = '&'): ConditionRow | null {
  const [firstField] = Object.keys(searchConfig)
  if (!firstField) {
    return null
  }
  return {
    key: conditionKey(),
    field: firstField,
    operator: searchConfig[firstField],
    connector,
    value: '',
  }
}

function rowsFromConditions(conditions: ConditionDraft[]): ConditionRow[] {
  return conditions.map((condition) => ({ ...condition, key: conditionKey() }))
}

function initialRows(domain: unknown[], searchConfig: Record<string, string>): ConditionRow[] {
  const conditions = conditionsFromDomain(domain)
  if (conditions && conditions.length > 0) {
    return rowsFromConditions(conditions)
  }
  const blank = blankRow(searchConfig)
  return blank ? [blank] : []
}

function formatLeafValue(value: unknown): string {
  if (typeof value === 'boolean') {
    return value ? 'true' : 'false'
  }
  if (value == null) {
    return ''
  }
  return String(value)
}

function ConditionValue({
  field,
  value,
  domain,
  statusNames,
  commitToForm = false,
  onChange,
}: {
  field: FieldMeta | undefined
  value: unknown
  domain?: unknown[]
  statusNames?: Map<number, string>
  commitToForm?: boolean
  onChange: (value: unknown) => void
}) {
  if (!field) {
    return (
      <input
        className="field-input"
        type="text"
        value={value == null ? '' : String(value)}
        onChange={(event) => onChange(event.target.value)}
      />
    )
  }

  const editable = field.readonly ? { ...field, readonly: false } : field
  const shownValue =
    statusNames && isStatusField(field) ? statusPickerValue(value, statusNames) : value
  return (
    <FieldValue
      field={editable}
      value={shownValue}
      mode="edit"
      domain={domain}
      commitToForm={commitToForm}
      onChange={onChange}
    />
  )
}

function DomainSearchPanel({
  page,
  domain,
  onChange,
  statusNames,
  rememberStatusName,
}: DomainSearchProps & {
  statusNames?: Map<number, string>
  rememberStatusName?: (value: unknown) => void
}) {
  const { t } = useTranslation()
  const { fieldsByName } = useModelFields(page.model)
  const searchConfig = page.search ?? {}
  const domainKey = JSON.stringify(domain)
  const [seenKey, setSeenKey] = useState(domainKey)
  const [rows, setRows] = useState(() => initialRows(domain, searchConfig))

  if (seenKey !== domainKey) {
    setSeenKey(domainKey)
    setRows(initialRows(domain, searchConfig))
  }

  function updateRow(
    key: string,
    patch: Partial<Pick<ConditionRow, 'field' | 'operator' | 'connector' | 'value'>>,
  ) {
    setRows((current) =>
      current.map((row) => {
        if (row.key !== key) {
          return row
        }
        const next = { ...row, ...patch }
        if (patch.field != null && patch.field !== row.field) {
          next.value = ''
          next.operator = searchConfig[patch.field] ?? row.operator
        }
        if (patch.value !== undefined) {
          next.value = storedConditionValue(patch.value)
        }
        return next
      }),
    )
  }

  function applyVisual() {
    onChange(rowsToDomain(rows, searchConfig))
  }

  return (
    <div
      className="domain-search"
      onKeyDown={(event) => {
        if (event.key === 'Enter') {
          event.preventDefault()
        }
      }}
    >
      <div className="domain-search__visual">
          {rows.map((row, index) => (
            <div className="domain-search__row" key={row.key}>
              {index > 0 ? (
                <label className="domain-search__connector">
                  <span className="domain-search__label">{t('search.connector')}</span>
                  <select
                    className="field-input"
                    aria-label={t('search.connector')}
                    value={row.connector}
                    onChange={(event) =>
                      updateRow(row.key, { connector: event.target.value === '|' ? '|' : '&' })
                    }
                  >
                    <option value="&">{t('search.and')}</option>
                    <option value="|">{t('search.or')}</option>
                  </select>
                </label>
              ) : null}
              <label>
                <span className="domain-search__label">{t('search.field')}</span>
                <select
                  className="field-input"
                  value={row.field}
                  onChange={(event) => updateRow(row.key, { field: event.target.value })}
                >
                  {Object.keys(searchConfig).map((fieldName) => (
                    <option key={fieldName} value={fieldName}>
                      {fieldLabel(fieldName, fieldsByName)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="domain-search__operator">
                <span className="domain-search__label">{t('search.operator')}</span>
                <select
                  className="field-input"
                  aria-label={t('search.operator')}
                  value={row.operator}
                  onChange={(event) => updateRow(row.key, { operator: event.target.value })}
                >
                  {DOMAIN_OPERATORS.map((operator) => (
                    <option key={operator} value={operator}>
                      {operator}
                    </option>
                  ))}
                </select>
              </label>
              <label className="domain-search__value">
                <span className="domain-search__label">{t('search.value')}</span>
                <ConditionValue
                  field={fieldsByName.get(row.field)}
                  value={row.value}
                  domain={searchValueDomain(page, fieldsByName.get(row.field))}
                  statusNames={statusNames}
                  commitToForm={false}
                  onChange={(value) => {
                    if (isStatusField(fieldsByName.get(row.field))) {
                      rememberStatusName?.(value)
                    }
                    updateRow(row.key, { value })
                  }}
                />
              </label>
              <button
                type="button"
                aria-label={t('search.removeCondition')}
                onClick={() => setRows((current) => current.filter((item) => item.key !== row.key))}
              >
                ×
              </button>
            </div>
          ))}
          <div className="domain-search__actions">
            <button
              type="button"
              onClick={() => {
                const next = blankRow(searchConfig)
                if (!next) {
                  return
                }
                setRows((current) => [...current, next])
              }}
            >
              {t('search.addCondition')}
            </button>
            <button type="button" className="search__confirm" onClick={applyVisual}>
              {t('search.apply')}
            </button>
          </div>
        </div>
    </div>
  )
}

function SearchBar({ page, domain, onChange, pinnedFilters = false }: DomainSearchProps) {
  const { t } = useTranslation()
  const { fieldsByName } = useModelFields(page.model)
  const searchConfig = page.search ?? {}
  const conditions = conditionsFromDomain(domain)
  const statusIds = useMemo(
    () => statusIdsFromDomain(domain, (fieldName) => isStatusField(fieldsByName.get(fieldName))),
    [domain, fieldsByName],
  )
  const { names: statusNames, rememberStatusName } = useStatusNames(statusIds)
  const [query, setQuery] = useState('')
  const [editorOpen, setEditorOpen] = useState(pinnedFilters)
  const filtersOpen = pinnedFilters || editorOpen

  useEffect(() => {
    if (!editorOpen || pinnedFilters) {
      return
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== 'Escape') {
        return
      }
      event.preventDefault()
      event.stopImmediatePropagation()
      setEditorOpen(false)
    }
    document.addEventListener('keydown', onKeyDown, true)
    return () => document.removeEventListener('keydown', onKeyDown, true)
  }, [editorOpen, pinnedFilters])

  function submitQuery() {
    const next = appendQuickSearch(domain, searchConfig, query)
    if (!next) {
      return
    }
    onChange(next)
    setQuery('')
  }

  return (
    <div className={pinnedFilters ? 'search-bar search-bar--pinned' : 'search-bar'}>
      <div className="search-bar__box">
        {domain.length > 0 ? (
          <ul className="search-bar__chips" aria-label={t('search.activeFilters')}>
            {conditions ? (
              conditions.map((condition, index) => (
                <li key={`${condition.field}-${index}`}>
                  {index > 0 ? (
                    <span className="search-bar__join">
                      {condition.connector === '|' ? t('search.or') : t('search.and')}
                    </span>
                  ) : null}
                  <span>
                    {fieldLabel(condition.field, fieldsByName)} {condition.operator}{' '}
                    {(isStatusField(fieldsByName.get(condition.field))
                      ? statusChipLabel(condition.value, statusNames)
                      : null) ?? formatLeafValue(condition.value)}
                  </span>
                  <button
                    type="button"
                    aria-label={t('search.removeCondition')}
                    onClick={() =>
                      onChange(rowsToDomain(conditions.filter((_, itemIndex) => itemIndex !== index), searchConfig))
                    }
                  >
                    ×
                  </button>
                </li>
              ))
            ) : (
              <li>
                <span>{t('search.customDomain')}</span>
                <button
                  type="button"
                  aria-label={t('search.removeCondition')}
                  onClick={() => onChange([])}
                >
                  ×
                </button>
              </li>
            )}
          </ul>
        ) : null}
        <input
          className="search-bar__input"
          type="search"
          placeholder={t('search.placeholder')}
          aria-label={t('search.placeholder')}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault()
              submitQuery()
            }
          }}
        />
        {domain.length > 0 ? (
          <button type="button" className="search-bar__clear" onClick={() => onChange([])}>
            {t('search.clear')}
          </button>
        ) : null}
        {pinnedFilters ? null : (
          <button
            type="button"
            className="search-bar__filters"
            aria-expanded={editorOpen}
            onClick={() => setEditorOpen((open) => !open)}
          >
            {t('search.filters')}
          </button>
        )}
      </div>
      {filtersOpen ? (
        <>
          {pinnedFilters ? null : (
            <button
              type="button"
              className="search-bar__backdrop"
              aria-label={t('modal.close')}
              onClick={() => setEditorOpen(false)}
            />
          )}
          <div
            className={pinnedFilters ? 'search-bar__pane search-bar__pane--inline' : 'search-bar__pane'}
            role="region"
            aria-label={t('search.filters')}
          >
            <DomainSearchPanel
              page={page}
              domain={domain}
              onChange={onChange}
              statusNames={statusNames}
              rememberStatusName={rememberStatusName}
            />
          </div>
        </>
      ) : null}
    </div>
  )
}

function FilterIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="domain-search__open-icon">
      <path fill="currentColor" d="M3 4h18l-7 8.5V20l-4-2v-5.5L3 4z" />
    </svg>
  )
}

export function DomainSearch(props: DomainSearchProps) {
  if (!hasListSearch(props.page)) {
    return null
  }
  return <SearchBar {...props} />
}

export function DomainSearchButton({
  page,
  domain,
  onChange,
}: {
  page: PageDefinition | null | undefined
  domain: unknown[]
  onChange: (domain: unknown[]) => void
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)

  if (!page || !hasListSearch(page)) {
    return null
  }

  const title = page.name ?? page.page_id
  const active = domain.length > 0
  return (
    <>
      <button
        type="button"
        className={active ? 'domain-search__open domain-search__open--active' : 'domain-search__open'}
        aria-label={active ? `${t('search.filters')} (${domain.length})` : t('search.filters')}
        onClick={() => setOpen(true)}
      >
        <FilterIcon />
      </button>
      {open ? (
        <Modal
          className="modal--domain-search"
          title={t('search.title', { title })}
          onClose={() => setOpen(false)}
        >
          <DomainSearch page={page} domain={domain} onChange={onChange} pinnedFilters />
        </Modal>
      ) : null}
    </>
  )
}
