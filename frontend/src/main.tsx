import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'
import { AppSettingsProvider } from '@/core/AppSettingsContext'
import { initI18n } from './i18n'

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
