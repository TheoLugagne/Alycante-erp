import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import './styles/index.css'
import { useAuth } from './AuthContext'
import { ModuleProvider } from './ModuleContext'
import { findActiveModule } from './menuUtils'
import type { MenuNode } from './types'
import { MenuShell } from './MenuShell'

interface AppShellProps {
  menus: MenuNode[]
  children: ReactNode
}

function AuthNav() {
  const { user, loading, logout } = useAuth()

  if (loading) {
    return null
  }

  if (user) {
    return (
      <div className="app-shell__auth">
        <span className="app-shell__auth-user">{user.name}</span>
        <Link to="/profile" className="app-shell__auth-link">
          Profile
        </Link>
        <button
          type="button"
          className="app-shell__auth-btn"
          onClick={() => void logout()}
        >
          Logout
        </button>
      </div>
    )
  }

  return (
    <div className="app-shell__auth">
      <Link to="/login" className="app-shell__auth-link">
        Login
      </Link>
      <Link to="/register" className="app-shell__auth-link">
        Register
      </Link>
    </div>
  )
}

export function AppShell({ menus, children }: AppShellProps) {
  const { pathname } = useLocation()
  const isHome = pathname === '/'
  const activeModule = !isHome ? findActiveModule(menus, pathname) : null

  return (
    <div className="app-shell">
      <header className="app-shell__header">
        <MenuShell menus={menus} showMenu={!isHome} />
        <AuthNav />
      </header>
      <main className={isHome ? 'app-shell__main app-shell__main--home' : 'app-shell__main'}>
        <ModuleProvider
          id={activeModule?.entry_id ?? null}
          name={activeModule?.name ?? null}
        >
          {children}
        </ModuleProvider>
      </main>
    </div>
  )
}
