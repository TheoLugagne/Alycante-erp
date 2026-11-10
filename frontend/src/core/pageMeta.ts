import type { PageDefinition, PageDefinitionInput, PageType } from './types'

function pluralize(name: string): string {
  if (name.length > 1 && name.endsWith('y') && !'aeiou'.includes(name.at(-2) ?? '')) {
    return `${name.slice(0, -1)}ies`
  }
  if (/(ss|x|z|ch|sh)$/.test(name)) {
    return `${name}es`
  }
  if (name.endsWith('s')) {
    return name
  }
  return `${name}s`
}

export function apiPrefixFromModel(modelName: string): string {
  const dotIndex = modelName.indexOf('.')
  if (dotIndex === -1) {
    throw new Error(`Invalid model name "${modelName}"; expected format 'module.model'.`)
  }
  const module = modelName.slice(0, dotIndex)
  const model = modelName.slice(dotIndex + 1)
  if (!module || !model) {
    throw new Error(`Invalid model name "${modelName}"; expected format 'module.model'.`)
  }
  return `${module}/${pluralize(model)}`
}

function apiRouteForPage(pageType: PageType, apiPrefix: string): string | undefined {
  if (pageType === 'list' || pageType === 'kanban' || pageType === 'calendar') {
    return `/api/${apiPrefix}/`
  }
  if (pageType === 'form') {
    return `/api/${apiPrefix}/<id>/`
  }
  return undefined
}

export function enrichPageDefinition(
  input: PageDefinitionInput,
  addon: string,
  component: string,
): PageDefinition {
  const apiPrefix =
    input.api_prefix ?? (input.model ? apiPrefixFromModel(input.model) : undefined)
  const apiRoute =
    input.api_route ?? (apiPrefix ? apiRouteForPage(input.type, apiPrefix) : undefined)

  const fieldSpecs = input.fields?.map((item) =>
    typeof item === 'string' ? { name: item } : { ...item },
  )
  const fieldNames = fieldSpecs?.map((spec) => spec.name)

  return {
    page_id: input.id,
    addon,
    type: input.type,
    path: input.path ?? '',
    name: input.name,
    model: input.model,
    component,
    fields: fieldNames,
    field_specs: fieldSpecs,
    search: input.search,
    actions: input.actions,
    create: input.create,
    api_prefix: apiPrefix,
    api_route: apiRoute,
    kanban: input.kanban,
    calendar: input.calendar,
    tabs: input.tabs,
  }
}
