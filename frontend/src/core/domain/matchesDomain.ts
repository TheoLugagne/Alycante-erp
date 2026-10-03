import { isX2ManyValue, parseRelationalRef, parseX2ManyValue } from '../fields/parseValues'
import type { ModelRecord } from '../types'

export type DomainContext = ModelRecord

function normalizeDomainValue(value: unknown): unknown {
  if (value === '' || value === false || value === null || value === undefined) {
    return null
  }
  const ref = parseRelationalRef(value)
  if (ref) {
    return ref.id
  }
  return value
}

function recordFieldValue(record: ModelRecord, fieldName: string): unknown {
  return normalizeDomainValue(record[fieldName])
}

function valuesEqual(left: unknown, right: unknown): boolean {
  return normalizeDomainValue(left) === normalizeDomainValue(right)
}

function collectRelationIds(value: unknown): number[] | null {
  if (isX2ManyValue(value)) {
    return parseX2ManyValue(value)?.ids ?? []
  }
  if (!Array.isArray(value)) {
    return null
  }
  const ids: number[] = []
  for (const item of value) {
    const ref = parseRelationalRef(item)
    if (ref) {
      ids.push(ref.id)
      continue
    }
    const number = Number(item)
    if (!Number.isNaN(number)) {
      ids.push(number)
    }
  }
  return ids
}

function expectedAsIds(value: unknown): number[] {
  const fromList = collectRelationIds(value)
  if (fromList) {
    return fromList
  }
  const normalized = normalizeDomainValue(value)
  return typeof normalized === 'number' ? [normalized] : []
}

function matchesX2Many(
  actualIds: number[],
  operator: string,
  expected: unknown,
): boolean | null {
  const expectedIds = expectedAsIds(expected)
  switch (operator) {
    case '=':
      return expectedIds.length > 0 && expectedIds.every((id) => actualIds.includes(id))
    case '!=':
      return expectedIds.length === 0 || expectedIds.every((id) => !actualIds.includes(id))
    case 'in':
      return expectedIds.some((id) => actualIds.includes(id))
    default:
      return null
  }
}

function resolveDomainExpected(value: unknown, context?: DomainContext): unknown {
  if (
    value != null &&
    typeof value === 'object' &&
    !Array.isArray(value) &&
    'ref' in value &&
    typeof (value as { ref: unknown }).ref === 'string'
  ) {
    const fieldName = (value as { ref: string }).ref
    return context?.[fieldName]
  }
  return value
}

function compareOrdered(actual: unknown, expected: unknown, operator: string): boolean {
  const left = normalizeDomainValue(actual)
  const right = normalizeDomainValue(expected)
  if (left == null || right == null) {
    return false
  }
  if (typeof left === 'number' && typeof right === 'number') {
    switch (operator) {
      case '>':
        return left > right
      case '<':
        return left < right
      case '>=':
        return left >= right
      case '<=':
        return left <= right
    }
  }
  const leftText = String(left)
  const rightText = String(right)
  switch (operator) {
    case '>':
      return leftText > rightText
    case '<':
      return leftText < rightText
    case '>=':
      return leftText >= rightText
    case '<=':
      return leftText <= rightText
    default:
      return false
  }
}

function matchesLike(actual: unknown, expected: unknown, caseInsensitive: boolean): boolean {
  const left = String(normalizeDomainValue(actual) ?? '')
  const right = String(normalizeDomainValue(expected) ?? '')
  if (caseInsensitive) {
    return left.toLowerCase().includes(right.toLowerCase())
  }
  return left.includes(right)
}

function matchesTerm(
  record: ModelRecord,
  term: unknown,
  context?: DomainContext,
): boolean | null {
  if (!Array.isArray(term) || term.length !== 3) {
    return null
  }

  const [field, operator, expectedRaw] = term
  if (typeof field !== 'string' || typeof operator !== 'string') {
    return null
  }

  const expected = resolveDomainExpected(expectedRaw, context)
  const actualIds = collectRelationIds(record[field])
  if (actualIds) {
    const x2manyResult = matchesX2Many(actualIds, operator, expected)
    if (x2manyResult != null) {
      return x2manyResult
    }
  }

  const actual = recordFieldValue(record, field)

  switch (operator) {
    case '=':
      return valuesEqual(actual, expected)
    case '!=':
      return !valuesEqual(actual, expected)
    case 'in':
      if (!Array.isArray(expected)) {
        return false
      }
      return expected.some((item) => valuesEqual(actual, item))
    case '>':
    case '<':
    case '>=':
    case '<=':
      return compareOrdered(actual, expected, operator)
    case 'like':
      return matchesLike(actual, expected, false)
    case 'ilike':
      return matchesLike(actual, expected, true)
    default:
      return null
  }
}

function matchesPrefix(
  record: ModelRecord,
  domain: unknown[],
  context?: DomainContext,
): boolean {
  const stack: boolean[] = []
  for (const token of [...domain].reverse()) {
    if (token === '&' || token === '|') {
      const right = stack.pop()
      const left = stack.pop()
      if (right === undefined || left === undefined) {
        return false
      }
      stack.push(token === '&' ? left && right : left || right)
      continue
    }
    const result = matchesTerm(record, token, context)
    stack.push(result === true)
  }
  return stack.length === 1 && stack[0] === true
}

/** Client-side domain filter aligned with ORM Phase 1 domain terms. */
export function matchesDomain(
  record: ModelRecord,
  domain: unknown[] | undefined,
  context?: DomainContext,
): boolean {
  if (!domain?.length) {
    return true
  }

  if (domain.some((term) => term === '&' || term === '|')) {
    return matchesPrefix(record, domain, context)
  }

  for (const term of domain) {
    const result = matchesTerm(record, term, context)
    if (result === false) {
      return false
    }
  }

  return true
}
