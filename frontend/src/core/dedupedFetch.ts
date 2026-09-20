import { getAcceptLanguage } from '@/i18n/localeHeader'

const inFlight = new Map<string, Promise<unknown>>()

const DEDUPE_METHODS = new Set(['GET', 'HEAD'])

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function textFromErrorBody(value: unknown): string | null {
  if (typeof value === 'string' && value.trim()) {
    return value.trim()
  }
  if (Array.isArray(value) && value.length > 0) {
    return textFromErrorBody(value[0])
  }
  return null
}

export async function parseApiErrorResponse(response: Response): Promise<string> {
  const body = (await response.json().catch(() => null)) as
    | { error?: unknown; detail?: unknown }
    | null
  const fromBody = textFromErrorBody(body?.error) ?? textFromErrorBody(body?.detail)
  if (fromBody) {
    return fromBody
  }
  if (response.status === 401) {
    return 'Authentication required.'
  }
  if (response.status === 403) {
    return 'You are not allowed to access this.'
  }
  return `${response.status} ${response.statusText}`
}

export function localeFetchInit(init?: RequestInit): RequestInit {
  const headers = new Headers(init?.headers)
  headers.set('Accept-Language', getAcceptLanguage())
  return { ...init, headers }
}

function withLocaleHeaders(init?: RequestInit): RequestInit {
  return localeFetchInit(init)
}

function requestKey(url: string, init?: RequestInit): string {
  const method = (init?.method ?? 'GET').toUpperCase()
  const credentials = init?.credentials ?? 'same-origin'
  const cache = init?.cache ?? ''
  const body =
    init?.body == null
      ? ''
      : typeof init.body === 'string'
        ? init.body
        : JSON.stringify(init.body)
  return `${method}:${url}:${credentials}:${String(cache)}:${body}`
}

export async function dedupedFetchJson<T>(
  url: string,
  init?: RequestInit,
  parseError?: (response: Response) => Promise<string>,
): Promise<T> {
  const method = (init?.method ?? 'GET').toUpperCase()
  const key = requestKey(url, init)

  if (DEDUPE_METHODS.has(method)) {
    const existing = inFlight.get(key)
    if (existing) {
      return existing as Promise<T>
    }
  }

  const promise = (async (): Promise<T> => {
    const response = await fetch(url, withLocaleHeaders(init))
    if (!response.ok) {
      const message = parseError
        ? await parseError(response)
        : await parseApiErrorResponse(response)
      throw new ApiError(message, response.status)
    }
    if (response.status === 204) {
      return undefined as T
    }
    return (await response.json()) as T
  })()

  const tracked = promise.finally(() => {
    if (DEDUPE_METHODS.has(method)) {
      inFlight.delete(key)
    }
  })

  if (DEDUPE_METHODS.has(method)) {
    inFlight.set(key, tracked)
  }

  return tracked
}
