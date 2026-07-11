import type { ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import './styles/index.css'
import { ModuleProvider } from './ModuleContext'
import { findActiveModule } from './menuUtils'
import type { MenuNode } from './types'
import { MenuShell } from './MenuShell'

interface AppShellProps {
  menus: MenuNode[]
  children: ReactNode
}

export function AppShell({ menus, children }: AppShellProps) {
  const { pathname } = useLocation()
  const isHome = pathname === '/'
  const activeModule = !isHome ? findActiveModule(menus, pathname) : null

  return (
    <div className="app-shell">
      <header className="app-shell__header">
        <MenuShell menus={menus} showMenu={!isHome} />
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
