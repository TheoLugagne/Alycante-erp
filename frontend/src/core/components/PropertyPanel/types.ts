export type PropertyType = 'text' | 'number' | 'date' | 'select' | 'checkbox' | 'user'

export interface PropertySelectOption {
  value: string
  label: string
}

export interface PropertyDefinition {
  id: number | string
  name: string
  property_type: PropertyType
  options?: PropertySelectOption[] | string[] | null
  sequence?: number | null
}

export interface PropertyEntry {
  definition: PropertyDefinition
  value: unknown
  value_id?: number | string | null
}

export interface PropertyPanelProps {
  properties: PropertyEntry[]
  onChange?: (propertyId: number | string, value: unknown) => void
  onSave?: () => void | Promise<void>
  loading?: boolean
  saving?: boolean
  collapsed?: boolean
  onToggleCollapsed?: () => void
  readOnly?: boolean
  className?: string
  title?: string
}
