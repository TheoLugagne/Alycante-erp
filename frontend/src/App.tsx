import { Suspense, useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { fetchMenus } from '@/core/api'
import { AuthProvider, useAuth } from '@/core/AuthContext'
import { AuthGate } from '@/core/AuthGate'
import { AppShell } from '@/core/AppShell'
import { ModelProvider } from '@/core/ModelContext'
import { PagePathsProvider } from '@/core/PagePathsContext'
import { discoverPages, type DiscoveredPage } from '@/core/discoverPages'
import { discoverStyles } from '@/core/discoverStyles'
import { HomePage } from '@/core/HomePage'
import type { MenuNode } from '@/core/types'

function AppContent() {
  const { t } = useTranslation()
  const { user, loading: authLoading } = useAuth()
  const [menus, setMenus] = useState<MenuNode[]>([])
  const [pages, setPages] = useState<DiscoveredPage[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadAppData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      if (user) {
        const [menuTree, discoveredPages] = await Promise.all([
          fetchMenus(),
          discoverPages(),
          discoverStyles(),
        ])
        setMenus(menuTree)
        setPages(discoveredPages)
      } else {
        const [discoveredPages] = await Promise.all([
          discoverPages(),
          discoverStyles(),
        ])
        setMenus([])
        setPages(discoveredPages)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t('status.failedLoadApp'))
    } finally {
      setLoading(false)
    }
  }, [t, user])

  useEffect(() => {
    if (authLoading) {
      return
    }
    void loadAppData()
  }, [authLoading, loadAppData])

  if (authLoading || loading) {
    return <p className="app-loading">{t('status.loadingApp')}</p>
  }

  if (error) {
    return <p className="app-loading app-loading--error">{error}</p>
  }

  return (
    <AuthGate>
      <PagePathsProvider pages={pages.map(({ page }) => page)}>
        <AppShell menus={menus}>
          <Routes>
            {pages.map(({ page, Component }) => (
              <Route
                key={page.page_id}
                path={page.path}
                element={
                  <Suspense fallback={<p className="page-status">{t('status.loadingPage')}</p>}>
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
            <Route path="*" element={<p className="page-status">{t('status.pageNotFound')}</p>} />
          </Routes>
        </AppShell>
      </PagePathsProvider>
    </AuthGate>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppContent />
      </AuthProvider>
    </BrowserRouter>
  )
}
