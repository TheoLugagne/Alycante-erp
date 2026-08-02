import { createModelRecord, fetchModelFields, patchModelRecord } from './api'
import { parseX2ManyValue } from './fields/parseValues'
import {
  findInverseFieldName,
  isNewX2ManyRecordId,
  isPersistedX2ManyRow,
  mergePreservedX2ManyRecord,
  recordsFromX2ManyValue,
  resolveX2ManyBaselineRecord,
} from './fields/relational/x2manyRecordUtils'
import type { FieldMeta, X2ManyRecord } from './fields/types'
import { serializeRecordPayload } from './formValues'
import type { ModelRecord } from './types'

const comodelFieldsCache = new Map<string, FieldMeta[]>()

export function clearComodelFieldsCache(): void {
  comodelFieldsCache.clear()
}

async function getComodelFieldsByName(
  modelName: string,
): Promise<Map<string, FieldMeta>> {
  let fields = comodelFieldsCache.get(modelName)
  if (!fields) {
    fields = await fetchModelFields(modelName)
    comodelFieldsCache.set(modelName, fields)
  }
  return new Map(fields.map((field) => [field.name, field]))
}

function editableComodelColumns(fieldsByName: Map<string, FieldMeta>): string[] {
  return [...fieldsByName.values()]
    .filter(
      (field) =>
        field.name !== 'id' &&
        !field.readonly &&
        field.store &&
        field.type !== 'one2many' &&
        field.type !== 'many2many',
    )
    .map((field) => field.name)
}

function recordPatchChanges(
  current: ModelRecord,
  original: ModelRecord | undefined,
  columns: string[],
  fieldsByName: Map<string, FieldMeta>,
): ModelRecord {
  const currentPayload = serializeRecordPayload(current, columns, fieldsByName)
  const originalPayload = original
    ? serializeRecordPayload(original, columns, fieldsByName)
    : {}

  const patch: ModelRecord = {}
  for (const [fieldName, value] of Object.entries(currentPayload)) {
    if (JSON.stringify(originalPayload[fieldName]) !== JSON.stringify(value)) {
      patch[fieldName] = value
    }
  }
  return patch
}

function replaceRecordId(
  records: X2ManyRecord[],
  tempId: number,
  saved: X2ManyRecord,
): X2ManyRecord[] {
  return records.map((record) =>
    record.id === tempId ? mergePreservedX2ManyRecord(record, saved) : record,
  )
}

export interface SaveNestedX2ManyOptions {
  parentModelName?: string | null
  parentRecordId?: number
}

export async function saveNestedX2ManyRecords(
  values: ModelRecord,
  sourceRecord: ModelRecord | null,
  parentFieldsByName: Map<string, FieldMeta>,
  parentFieldNames: string[],
  options: SaveNestedX2ManyOptions = {},
): Promise<ModelRecord> {
  const nextValues: ModelRecord = { ...values }
  const { parentModelName, parentRecordId } = options

  for (const fieldName of parentFieldNames) {
    const field = parentFieldsByName.get(fieldName)
    if (
      !field ||
      (field.type !== 'one2many' && field.type !== 'many2many') ||
      !field.related_model
    ) {
      continue
    }

    const current = parseX2ManyValue(values[fieldName])
    if (!current || current.count === 0) {
      continue
    }

    const original = parseX2ManyValue(sourceRecord?.[fieldName])
    const comodelFieldsByName = await getComodelFieldsByName(field.related_model)
    const editableColumns = editableComodelColumns(comodelFieldsByName)
    let records = recordsFromX2ManyValue(current)
    const inverseFieldName =
      field.type === 'one2many'
        ? findInverseFieldName(comodelFieldsByName, parentModelName)
        : undefined

    for (const record of records) {
      if (!isNewX2ManyRecordId(record.id)) {
        continue
      }

      const createPayload = serializeRecordPayload(record, editableColumns, comodelFieldsByName)
      if (
        field.type === 'one2many' &&
        inverseFieldName &&
        parentRecordId != null &&
        createPayload[inverseFieldName] == null
      ) {
        createPayload[inverseFieldName] = parentRecordId
      }

      const saved = await createModelRecord(field.related_model, createPayload)
      records = replaceRecordId(records, record.id, saved as X2ManyRecord)
    }

    for (const record of records) {
      if (isNewX2ManyRecordId(record.id)) {
        continue
      }

      // many2many links are persisted on the parent record only.
      if (field.type === 'many2many') {
        continue
      }

      if (!isPersistedX2ManyRow(original, record.id)) {
        // one2many: row linked via "Add existing" in this session — inverse set on parent.
        continue
      }

      const originalRecord = resolveX2ManyBaselineRecord(original, record.id)
      const patch = recordPatchChanges(
        record,
        originalRecord,
        editableColumns,
        comodelFieldsByName,
      )
      if (Object.keys(patch).length === 0) {
        continue
      }
      const saved = await patchModelRecord(field.related_model, record.id, patch)
      records = replaceRecordId(records, record.id, saved as X2ManyRecord)
    }

    const ids = records.filter((record) => !isNewX2ManyRecordId(record.id)).map((record) => record.id)
    nextValues[fieldName] = {
      ids,
      count: records.length,
      records,
    }
  }

  return nextValues
}
