import { Link } from 'react-router-dom'
import { modulesFromMenus } from './menuUtils'
import type { MenuNode } from './types'

interface HomePageProps {
  menus: MenuNode[]
}

function moduleInitial(name: string): string {
  return name.trim().charAt(0).toUpperCase() || '?'
}

export function HomePage({ menus }: HomePageProps) {
  const modules = modulesFromMenus(menus)

  return (
    <div className="home-page">
      <header className="home-page__header">
        <h1 className="home-page__title">Applications</h1>
        <p className="home-page__subtitle">Select a module to get started</p>
      </header>

      {modules.length === 0 ? (
        <p className="home-page__empty">No modules installed.</p>
      ) : (
        <ul className="module-grid">
          {modules.map((module) => (
            <li key={module.entry_id}>
              <Link to={module.path} className="module-card">
                <span className="module-card__icon" aria-hidden="true">
                  {moduleInitial(module.name)}
                </span>
                <span className="module-card__body">
                  <span className="module-card__name">{module.name}</span>
                  {module.menuItems.length > 0 && (
                    <span className="module-card__meta">
                      {module.menuItems.length}{' '}
                      {module.menuItems.length === 1 ? 'menu' : 'menus'}
                    </span>
                  )}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
