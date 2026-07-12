import { type ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './AuthContext'

const PUBLIC_PATHS = new Set(['/login', '/register'])

interface AuthGateProps {
  children: ReactNode
}

export function AuthGate({ children }: AuthGateProps) {
  const { user, loading } = useAuth()
  const { pathname } = useLocation()

  if (loading) {
    return <p className="app-loading">Loading…</p>
  }

  if (!user && !PUBLIC_PATHS.has(pathname)) {
    return <Navigate to="/login" replace />
  }

  return children
}
