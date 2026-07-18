import type { FieldMeta } from '../types'

export function resolveX2ManyColumns(
  listPageFields: string[] | undefined,
  comodelFields: FieldMeta[],
  parentModelName: string | null | undefined,
): string[] {
  const configured = listPageFields?.filter((name) => name !== 'id') ?? []
  const source =
    configured.length > 0
      ? configured
      : comodelFields
          .filter(
            (field) =>
              field.name !== 'id' &&
              field.type !== 'one2many' &&
              field.type !== 'many2many',
          )
          .map((field) => field.name)

  return source.filter((fieldName) => {
    const field = comodelFields.find((item) => item.name === fieldName)
    if (!field) {
      return true
    }
    if (
      parentModelName &&
      field.type === 'many2one' &&
      field.related_model === parentModelName
    ) {
      return false
    }
    return true
  })
}
