import { Suspense, useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { fetchMenus } from '@/core/api'
import { AuthProvider } from '@/core/AuthContext'
import { AuthGate } from '@/core/AuthGate'
import { AppShell } from '@/core/AppShell'
import { ModelProvider } from '@/core/ModelContext'
import { PagePathsProvider } from '@/core/PagePathsContext'
import { discoverPages, type DiscoveredPage } from '@/core/discoverPages'
import { discoverStyles } from '@/core/discoverStyles'
import { HomePage } from '@/core/HomePage'
import type { MenuNode } from '@/core/types'

export default function App() {
  const [menus, setMenus] = useState<MenuNode[]>([])
  const [pages, setPages] = useState<DiscoveredPage[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        const [menuTree, discoveredPages] = await Promise.all([
          fetchMenus(),
          discoverPages(),
          discoverStyles(),
        ])
        if (!cancelled) {
          setMenus(menuTree)
          setPages(discoveredPages)
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load app data.')
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    void load()
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) {
    return <p className="app-loading">Loading application…</p>
  }

  if (error) {
    return <p className="app-loading app-loading--error">{error}</p>
  }

  return (
    <BrowserRouter>
      <AuthProvider>
        <AuthGate>
          <PagePathsProvider pages={pages.map(({ page }) => page)}>
            <AppShell menus={menus}>
              <Routes>
                {pages.map(({ page, Component }) => (
                  <Route
                    key={page.page_id}
                    path={page.path}
                    element={
                      <Suspense fallback={<p className="page-status">Loading page…</p>}>
                        <ModelProvider
                          id={page.model ?? page.page_id}
                          name={page.name ?? page.page_id}
                        >
                          <Component page={page} />
                        </ModelProvider>
                      </Suspense>
                    }
                  />
                ))}
                <Route path="/" element={<HomePage menus={menus} />} />
                <Route path="*" element={<p className="page-status">Page not found.</p>} />
              </Routes>
            </AppShell>
          </PagePathsProvider>
        </AuthGate>
      </AuthProvider>
    </BrowserRouter>
  )
}
