export const DOMAIN_OPERATORS = ['=', '!=', '>', '<', '>=', '<=', 'in', 'like', 'ilike'] as const

export type DomainOperator = (typeof DOMAIN_OPERATORS)[number]

export type DomainConnector = '&' | '|'

export type DomainLeaf = [string, string, unknown]

export interface ConditionDraft {
  field: string
  operator: string
  connector: DomainConnector
  value: unknown
}

export type DomainParseError =
  | 'invalid_json'
  | 'not_list'
  | 'invalid_leaf'
  | 'invalid_domain'
  | 'unknown_field'
  | 'operator_mismatch'

export type DomainParseResult =
  | { ok: true; domain: unknown[] }
  | { ok: false; error: DomainParseError; field?: string; operator?: string }

export function hasListSearch(
  page: { search?: Record<string, string> } | null | undefined,
): boolean {
  return page?.search != null && Object.keys(page.search).length > 0
}

export function storedConditionValue(value: unknown): unknown {
  if (value != null && typeof value === 'object' && !Array.isArray(value) && 'id' in value) {
    const id = Number((value as { id: unknown }).id)
    if (!Number.isNaN(id)) {
      return id
    }
  }
  return value
}

export function hasFilterValue(value: unknown): boolean {
  return value != null && value !== ''
}

export function domainToText(domain: unknown[]): string {
  return JSON.stringify(domain, null, 2)
}

function isDomainLeaf(term: unknown): term is DomainLeaf {
  return (
    Array.isArray(term) &&
    term.length === 3 &&
    typeof term[0] === 'string' &&
    typeof term[1] === 'string'
  )
}

function isDomainOperator(operator: string): operator is DomainOperator {
  return (DOMAIN_OPERATORS as readonly string[]).includes(operator)
}

type DomainExpr =
  | { kind: 'leaf'; leaf: DomainLeaf }
  | { kind: 'op'; op: DomainConnector; left: DomainExpr; right: DomainExpr }

function parsePrefix(tokens: unknown[], cursor: { i: number }): DomainExpr | null {
  if (cursor.i >= tokens.length) {
    return null
  }
  const token = tokens[cursor.i]
  cursor.i += 1
  if (token === '&' || token === '|') {
    const left = parsePrefix(tokens, cursor)
    const right = parsePrefix(tokens, cursor)
    if (!left || !right) {
      return null
    }
    return { kind: 'op', op: token, left, right }
  }
  if (!isDomainLeaf(token)) {
    return null
  }
  return {
    kind: 'leaf',
    leaf: [token[0], token[1], storedConditionValue(token[2])],
  }
}

function isLeftChain(expr: DomainExpr): boolean {
  if (expr.kind === 'leaf') {
    return true
  }
  return expr.right.kind === 'leaf' && isLeftChain(expr.left)
}

function chainToConditions(expr: DomainExpr, connector: DomainConnector): ConditionDraft[] {
  if (expr.kind === 'leaf') {
    return [
      {
        field: expr.leaf[0],
        operator: expr.leaf[1],
        connector,
        value: expr.leaf[2],
      },
    ]
  }
  return [
    ...chainToConditions(expr.left, connector),
    ...chainToConditions(expr.right, expr.op),
  ]
}

export function conditionsFromDomain(domain: unknown[]): ConditionDraft[] | null {
  if (domain.length === 0) {
    return []
  }
  const hasCombinator = domain.some((term) => term === '&' || term === '|')
  if (!hasCombinator) {
    if (!domain.every(isDomainLeaf)) {
      return null
    }
    return domain.map((term) => ({
      field: term[0],
      operator: term[1],
      connector: '&' as const,
      value: storedConditionValue(term[2]),
    }))
  }

  const cursor = { i: 0 }
  const expr = parsePrefix(domain, cursor)
  if (!expr || cursor.i !== domain.length || !isLeftChain(expr)) {
    return null
  }
  return chainToConditions(expr, '&')
}

export function parseDomainText(
  text: string,
  searchConfig: Record<string, string>,
): DomainParseResult {
  const trimmed = text.trim()
  if (!trimmed) {
    return { ok: true, domain: [] }
  }

  let parsed: unknown
  try {
    parsed = JSON.parse(trimmed)
  } catch {
    return { ok: false, error: 'invalid_json' }
  }

  if (!Array.isArray(parsed)) {
    return { ok: false, error: 'not_list' }
  }

  const domain: unknown[] = []
  for (const term of parsed) {
    if (term === '&' || term === '|') {
      domain.push(term)
      continue
    }
    if (!isDomainLeaf(term)) {
      return { ok: false, error: 'invalid_leaf' }
    }
    const [field, operator, value] = term
    if (!searchConfig[field]) {
      return { ok: false, error: 'unknown_field', field }
    }
    if (!isDomainOperator(operator)) {
      return { ok: false, error: 'operator_mismatch', field, operator }
    }
    domain.push([field, operator, storedConditionValue(value)])
  }

  const hasCombinator = domain.some((term) => term === '&' || term === '|')
  if (hasCombinator) {
    const cursor = { i: 0 }
    const expr = parsePrefix(domain, cursor)
    if (!expr || cursor.i !== domain.length) {
      return { ok: false, error: 'invalid_domain' }
    }
  }

  return { ok: true, domain }
}

export function domainFromSearchParam(
  raw: string | null,
  searchConfig: Record<string, string> | undefined,
): unknown[] {
  if (!raw?.trim() || !searchConfig) {
    return []
  }
  const parsed = parseDomainText(raw, searchConfig)
  return parsed.ok ? parsed.domain : []
}

export function appendDomainParam(apiRoute: string, domain: unknown[] | undefined): string {
  if (!domain?.length) {
    return apiRoute
  }

  const [path, query = ''] = apiRoute.split('?')
  const params = new URLSearchParams(query)
  params.set('domain', JSON.stringify(domain))
  const serialized = params.toString()
  return serialized ? `${path}?${serialized}` : path
}

export function quickSearchField(searchConfig: Record<string, string>): string | undefined {
  const names = Object.keys(searchConfig)
  return (
    names.find((name) => searchConfig[name] === 'ilike' || searchConfig[name] === 'like') ??
    names[0]
  )
}

export function appendQuickSearch(
  domain: unknown[],
  searchConfig: Record<string, string>,
  query: string,
): unknown[] | null {
  const trimmed = query.trim()
  const field = quickSearchField(searchConfig)
  if (!trimmed || !field) {
    return null
  }
  const leaf: DomainLeaf = [field, searchConfig[field], trimmed]
  if (domain.length === 0) {
    return [leaf]
  }
  if (domain.some((term) => term === '&' || term === '|')) {
    return ['&', ...domain, leaf]
  }
  return [...domain, leaf]
}

export function rowsToDomain(
  rows: {
    field: string
    operator?: string
    connector?: DomainConnector
    value: unknown
  }[],
  searchConfig: Record<string, string>,
): unknown[] {
  const complete: ConditionDraft[] = []
  for (const row of rows) {
    const operator = row.operator || searchConfig[row.field]
    if (!operator || !isDomainOperator(operator) || !searchConfig[row.field] || !hasFilterValue(row.value)) {
      continue
    }
    complete.push({
      field: row.field,
      operator,
      connector: row.connector ?? '&',
      value: storedConditionValue(row.value),
    })
  }
  if (complete.length === 0) {
    return []
  }
  const leaves: DomainLeaf[] = complete.map((row) => [row.field, row.operator, row.value])
  if (complete.every((row, index) => index === 0 || row.connector === '&')) {
    return leaves
  }

  let expr: unknown[] = [leaves[0]]
  for (let index = 1; index < complete.length; index += 1) {
    expr = [complete[index].connector, ...expr, leaves[index]]
  }
  return expr
}
