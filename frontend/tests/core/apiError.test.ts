import { describe, expect, it } from 'vitest'
import { messageFromApiError } from '@/core/apiError'
import { ApiError, parseApiErrorResponse } from '@/core/dedupedFetch'

const t = (key: string) => key

describe('parseApiErrorResponse', () => {
  it('reads the API error body instead of the HTTP status text', async () => {
    const response = new Response(
      JSON.stringify({ error: 'You are not allowed to read records of model \'core.users\'.' }),
      { status: 403, statusText: 'Forbidden' },
    )
    await expect(parseApiErrorResponse(response)).resolves.toBe(
      "You are not allowed to read records of model 'core.users'.",
    )
  })

  it('falls back to a proper unauthorized message', async () => {
    const response = new Response('', { status: 401, statusText: 'Unauthorized' })
    await expect(parseApiErrorResponse(response)).resolves.toBe('Authentication required.')
  })

  it('falls back to a proper forbidden message', async () => {
    const response = new Response('', { status: 403, statusText: 'Forbidden' })
    await expect(parseApiErrorResponse(response)).resolves.toBe(
      'You are not allowed to access this.',
    )
  })
})

describe('messageFromApiError', () => {
  it('maps 401 to the unauthorized translation', () => {
    expect(messageFromApiError(new ApiError('Authentication required.', 401), t)).toBe(
      'errors.unauthorized',
    )
  })

  it('maps 403 to the relational picker translation', () => {
    expect(
      messageFromApiError(new ApiError('403 Forbidden', 403), t, {
        forbiddenKey: 'search.forbidden',
      }),
    ).toBe('search.forbidden')
  })

  it('maps raw HTTP unauthorized text', () => {
    expect(messageFromApiError(new Error('401 Unauthorized'), t)).toBe('errors.unauthorized')
  })
})
