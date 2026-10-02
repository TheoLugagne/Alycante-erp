import { resolveX2ManyDisplayMode } from './fields/relational/resolveX2ManyDisplayMode'
import type { FieldSpecPosition } from './types'

export interface FormFieldLayoutInput {
  name: string
  pos?: FieldSpecPosition
  fieldType?: string
  widget?: string
}

export interface LaidOutFormField {
  name: string
  column: FieldSpecPosition
  /** 1-based grid row. An explicit column keeps later automatic fields from filling an earlier hole. */
  row: number
}

/**
 * Pack form fields into rows of two. Relational list widgets always span both columns.
 * Automatic fields fill left then right and do not backfill a hole left by an explicit right.
 */
export function layoutFormFields(fields: readonly FormFieldLayoutInput[]): LaidOutFormField[] {
  const placed: LaidOutFormField[] = []
  let row = 1
  let leftTaken = false
  let rightTaken = false
  let autoRow = 1
  let autoColumn: 'left' | 'right' = 'left'

  const startNewRow = () => {
    row += 1
    leftTaken = false
    rightTaken = false
    autoRow = row
    autoColumn = 'left'
  }

  const bumpAutoPast = (column: 'left' | 'right') => {
    if (autoRow < row) {
      autoRow = row
      autoColumn = 'left'
    }
    if (autoRow !== row) {
      return
    }
    if (column === 'left' && !rightTaken) {
      autoColumn = 'right'
      return
    }
    autoRow = row + 1
    autoColumn = 'left'
  }

  for (const field of fields) {
    if (spansFullRow(field)) {
      if (leftTaken || rightTaken) {
        startNewRow()
      }
      placed.push({ name: field.name, column: 'full', row })
      startNewRow()
      continue
    }

    if (field.pos === 'left' || field.pos === 'right') {
      const column = field.pos
      const taken = column === 'left' ? leftTaken : rightTaken
      if (taken) {
        startNewRow()
      }
      if (column === 'left') {
        leftTaken = true
      } else {
        rightTaken = true
      }
      placed.push({ name: field.name, column, row })
      bumpAutoPast(column)
      if (leftTaken && rightTaken) {
        startNewRow()
      }
      continue
    }

    if (autoRow !== row) {
      row = autoRow
      leftTaken = false
      rightTaken = false
    }
    const column = autoColumn
    if (column === 'left') {
      leftTaken = true
      autoColumn = 'right'
    } else {
      rightTaken = true
    }
    placed.push({ name: field.name, column, row })
    if (column === 'right') {
      startNewRow()
    }
  }

  return placed
}

const DEFAULT_FORM_FIELD_SEQUENCE = 10

export interface FormRegionInput extends FormFieldLayoutInput {
  tab?: string
  sequence?: number
}

export interface FormTabRegion {
  id: string
  fields: LaidOutFormField[]
}

export interface LaidOutFormRegions {
  header: LaidOutFormField[]
  tabs: FormTabRegion[]
}

/**
 * Split fields into the header and one region per declared tab, sort each region
 * by sequence (default 10, then declaration order), then pack that region on its own.
 * Tabs are ordered the same way. A declared tab with no fields is omitted.
 * Sequence does not cross regions.
 */
export function layoutFormRegions(
  fields: readonly FormRegionInput[],
  tabs: readonly { id: string; sequence?: number }[],
): LaidOutFormRegions {
  const orderedTabs = tabs
    .map((tab, order) => ({ tab, order }))
    .sort((left, right) => {
      const sequenceDiff = fieldSequence(left.tab.sequence) - fieldSequence(right.tab.sequence)
      if (sequenceDiff !== 0) {
        return sequenceDiff
      }
      return left.order - right.order
    })
    .map((entry) => entry.tab)
  const tabIds = new Set(orderedTabs.map((tab) => tab.id))
  const header: Array<FormRegionInput & { order: number }> = []
  const byTab = new Map<string, Array<FormRegionInput & { order: number }>>()
  for (const tab of orderedTabs) {
    byTab.set(tab.id, [])
  }

  fields.forEach((field, order) => {
    const entry = { ...field, order }
    if (field.tab && tabIds.has(field.tab)) {
      byTab.get(field.tab)?.push(entry)
      return
    }
    header.push(entry)
  })

  const pack = (regionFields: Array<FormRegionInput & { order: number }>) =>
    layoutFormFields([...regionFields].sort(compareRegionOrder))

  return {
    header: pack(header),
    tabs: orderedTabs
      .map((tab) => ({
        id: tab.id,
        fields: pack(byTab.get(tab.id) ?? []),
      }))
      .filter((tab) => tab.fields.length > 0),
  }
}

function compareRegionOrder(
  left: { sequence?: number; order: number },
  right: { sequence?: number; order: number },
): number {
  const sequenceDiff = fieldSequence(left.sequence) - fieldSequence(right.sequence)
  if (sequenceDiff !== 0) {
    return sequenceDiff
  }
  return left.order - right.order
}

function fieldSequence(sequence: number | undefined): number {
  return typeof sequence === 'number' && Number.isFinite(sequence)
    ? sequence
    : DEFAULT_FORM_FIELD_SEQUENCE
}

function spansFullRow(field: FormFieldLayoutInput): boolean {
  return field.pos === 'full' || isRelationalList(field)
}

function isRelationalList(field: FormFieldLayoutInput): boolean {
  if (field.fieldType !== 'one2many' && field.fieldType !== 'many2many') {
    return false
  }
  return resolveX2ManyDisplayMode(field.fieldType, field.widget, 'edit') === 'list'
}
