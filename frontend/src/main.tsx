import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'
import { AppSettingsProvider } from '@/core/AppSettingsContext'
import { restorePathFromReloadHash } from '@/core/reloadApp'
import { initI18n } from './i18n'

restorePathFromReloadHash()

async function bootstrap() {
  const settings = await initI18n()
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <AppSettingsProvider initial={settings}>
        <App />
      </AppSettingsProvider>
    </StrictMode>,
  )
}

void bootstrap()
