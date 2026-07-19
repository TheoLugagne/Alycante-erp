import { useTranslation } from 'react-i18next'
import { NavLink, useLocation } from 'react-router-dom'
import { useApplicationName } from './AppSettingsContext'
import { moduleMenuItems } from './menuUtils'
import type { MenuNode } from './types'

interface MenuShellProps {
  menus: MenuNode[]
  showMenu?: boolean
}

function MenuBranch({ nodes }: { nodes: MenuNode[] }) {
  return (
    <ul className="menu-branch">
      {nodes.map((node) => (
        <li key={node.entry_id} className="menu-branch__item">
          {node.frontend_path ? (
            <NavLink
              to={node.frontend_path}
              className={({ isActive }) =>
                isActive ? 'menu-link menu-link--active' : 'menu-link'
              }
            >
              {node.name}
            </NavLink>
          ) : (
            <>
              <span className="menu-folder">{node.name}</span>
              {node.children.length > 0 && (
                <ul className="menu-dropdown">
                  <MenuBranch nodes={node.children} />
                </ul>
              )}
            </>
          )}
        </li>
      ))}
    </ul>
  )
}

export function MenuShell({ menus, showMenu = true }: MenuShellProps) {
  const { t } = useTranslation()
  const applicationName = useApplicationName()
  const { pathname } = useLocation()
  const items = showMenu ? moduleMenuItems(menus, pathname) : []

  return (
    <nav className="menu-shell" aria-label={t('nav.main')}>
      <NavLink to="/" end className="menu-shell__brand">
        {applicationName}
      </NavLink>
      {items.length > 0 && (
        <div className="menu-shell__items">
          <MenuBranch nodes={items} />
        </div>
      )}
    </nav>
  )
}
