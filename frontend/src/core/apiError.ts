import { ApiError } from './dedupedFetch'

function isUnauthorizedMessage(message: string): boolean {
  return /^(?:\d{3}\s+)?unauthorized\.?$/i.test(message.trim())
}

function isForbiddenMessage(message: string): boolean {
  return /^(?:\d{3}\s+)?forbidden\.?$/i.test(message.trim())
}

type Translate = (key: string, options?: Record<string, unknown>) => string

export function messageFromApiError(
  err: unknown,
  t: Translate,
  options?: { forbiddenKey?: string; fallbackKey?: string },
): string {
  const forbiddenKey = options?.forbiddenKey ?? 'errors.forbidden'
  const fallbackKey = options?.fallbackKey ?? 'errors.failedLoadRecords'

  if (err instanceof ApiError) {
    if (err.status === 401 || isUnauthorizedMessage(err.message)) {
      return t('errors.unauthorized')
    }
    if (err.status === 403 || isForbiddenMessage(err.message)) {
      return t(forbiddenKey)
    }
    if (err.message) {
      return err.message
    }
  }

  if (err instanceof Error && err.message) {
    if (isUnauthorizedMessage(err.message)) {
      return t('errors.unauthorized')
    }
    if (isForbiddenMessage(err.message)) {
      return t(forbiddenKey)
    }
    return err.message
  }

  return t(fallbackKey)
}
