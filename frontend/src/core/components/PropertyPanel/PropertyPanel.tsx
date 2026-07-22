import { useMemo } from 'react'
import type { PropertyDefinition, PropertyEntry, PropertyPanelProps, PropertySelectOption } from './types'

function normalizeSelectOptions(
  options: PropertyDefinition['options'],
): PropertySelectOption[] {
  if (!options) {
    return []
  }
  return options.map((option) => {
    if (typeof option === 'string') {
      return { value: option, label: option }
    }
    return option
  })
}

interface PropertyFieldProps {
  entry: PropertyEntry
  readOnly: boolean
  onChange?: (propertyId: number | string, value: unknown) => void
}

function PropertyField({ entry, readOnly, onChange }: PropertyFieldProps) {
  const { definition, value } = entry
  const propertyId = definition.id
  const disabled = readOnly

  if (definition.property_type === 'checkbox') {
    return (
      <label className="property-panel__checkbox">
        <input
          type="checkbox"
          checked={Boolean(value)}
          disabled={disabled}
          onChange={(event) => onChange?.(propertyId, event.target.checked)}
        />
        <span>{definition.name}</span>
      </label>
    )
  }

  if (definition.property_type === 'select') {
    const options = normalizeSelectOptions(definition.options)
    return (
      <>
        <label className="property-panel__label" htmlFor={`property-${propertyId}`}>
          {definition.name}
        </label>
        <select
          id={`property-${propertyId}`}
          className="property-panel__input"
          value={value == null ? '' : String(value)}
          disabled={disabled}
          onChange={(event) =>
            onChange?.(propertyId, event.target.value === '' ? null : event.target.value)
          }
        >
          <option value="">—</option>
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </>
    )
  }

  const inputType =
    definition.property_type === 'number'
      ? 'number'
      : definition.property_type === 'date'
        ? 'date'
        : 'text'

  return (
    <>
      <label className="property-panel__label" htmlFor={`property-${propertyId}`}>
        {definition.name}
      </label>
      <input
        id={`property-${propertyId}`}
        className="property-panel__input"
        type={inputType}
        value={value == null ? '' : String(value)}
        disabled={disabled}
        onChange={(event) => {
          const nextValue = event.target.value
          if (definition.property_type === 'number') {
            onChange?.(propertyId, nextValue === '' ? null : Number(nextValue))
            return
          }
          if (definition.property_type === 'user') {
            onChange?.(propertyId, nextValue === '' ? null : Number(nextValue))
            return
          }
          onChange?.(propertyId, nextValue === '' ? null : nextValue)
        }}
      />
    </>
  )
}

export function PropertyPanel({
  properties,
  onChange,
  onSave,
  loading = false,
  saving = false,
  collapsed = false,
  onToggleCollapsed,
  readOnly = false,
  className,
  title = 'Properties',
}: PropertyPanelProps) {
  const sortedProperties = useMemo(
    () =>
      [...properties].sort(
        (left, right) =>
          Number(left.definition.sequence ?? 0) - Number(right.definition.sequence ?? 0) ||
          String(left.definition.name).localeCompare(String(right.definition.name)),
      ),
    [properties],
  )

  const rootClassName = ['property-panel', className].filter(Boolean).join(' ')

  return (
    <aside className={rootClassName}>
      <div className="property-panel__header">
        <button
          type="button"
          className="property-panel__toggle"
          aria-expanded={!collapsed}
          onClick={onToggleCollapsed}
        >
          {title}
        </button>
        {onSave && !readOnly ? (
          <button
            type="button"
            className="property-panel__save"
            disabled={loading || saving}
            onClick={() => void onSave()}
          >
            {saving ? 'Saving…' : 'Save'}
          </button>
        ) : null}
      </div>
      {!collapsed ? (
        <div className="property-panel__body">
          {loading ? <p className="property-panel__status">Loading…</p> : null}
          {!loading && sortedProperties.length === 0 ? (
            <p className="property-panel__status">No properties defined.</p>
          ) : null}
          {sortedProperties.map((entry) => (
            <div key={String(entry.definition.id)} className="property-panel__field">
              <PropertyField entry={entry} readOnly={readOnly} onChange={onChange} />
            </div>
          ))}
        </div>
      ) : null}
    </aside>
  )
}

export function propertyBadges(properties: PropertyEntry[]): Array<{ id: string; label: string }> {
  return properties
    .filter((entry) => entry.value != null && entry.value !== '' && entry.value !== false)
    .map((entry) => ({
      id: String(entry.definition.id),
      label: `${entry.definition.name}: ${
        entry.definition.property_type === 'checkbox'
          ? entry.value
            ? 'Yes'
            : 'No'
          : String(entry.value)
      }`,
    }))
}
