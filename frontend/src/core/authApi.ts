import { dedupedFetchJson } from './dedupedFetch'

export interface UserProfile {
  id: number
  name: string
  email: string
  is_active: boolean
  is_superuser: boolean
  group_ids: number[]
}

interface AuthErrorBody {
  error?: string
}

const AUTH_BASE = '/api/auth'

async function parseAuthError(response: Response): Promise<string> {
  const body = (await response.json().catch(() => null)) as AuthErrorBody | null
  return body?.error ?? `${response.status} ${response.statusText}`
}

async function authFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  return dedupedFetchJson<T>(
    `${AUTH_BASE}${path}`,
    {
      credentials: 'include',
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    },
    parseAuthError,
  )
}

export function login(email: string, password: string): Promise<UserProfile> {
  return authFetch<UserProfile>('/login/', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export function register(
  name: string,
  email: string,
  password: string,
): Promise<UserProfile> {
  return authFetch<UserProfile>('/register/', {
    method: 'POST',
    body: JSON.stringify({ name, email, password }),
  })
}

export function logout(): Promise<{ status: string }> {
  return authFetch<{ status: string }>('/logout/', {
    method: 'POST',
  })
}

export function fetchMe(): Promise<UserProfile> {
  return authFetch<UserProfile>('/me/')
}

export interface ProfileUpdatePayload {
  name?: string
  email?: string
  password?: string
}

export function updateProfile(values: ProfileUpdatePayload): Promise<UserProfile> {
  return authFetch<UserProfile>('/me/', {
    method: 'PATCH',
    body: JSON.stringify(values),
  })
}
