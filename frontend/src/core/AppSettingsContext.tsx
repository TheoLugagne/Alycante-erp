import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  type ReactNode,
} from 'react'
import { reloadApp } from './reloadApp'
import type { ModelRecord } from './types'
import type { BootstrapPayload } from '@/i18n'

interface AppSettingsContextValue {
  applicationName: string
  registrationAllowed: boolean
  applyParameters: (record: ModelRecord) => void
}

const AppSettingsContext = createContext<AppSettingsContextValue | null>(null)

interface AppSettingsProviderProps {
  initial: BootstrapPayload
  children: ReactNode
}

export function AppSettingsProvider({ initial, children }: AppSettingsProviderProps) {
  const applicationName = initial.application_name
  const registrationAllowed = initial.allow_registration

  const applyParameters = useCallback((_record: ModelRecord) => {
    reloadApp()
  }, [])

  const value = useMemo(
    () => ({
      applicationName,
      registrationAllowed,
      applyParameters,
    }),
    [applicationName, registrationAllowed, applyParameters],
  )

  return (
    <AppSettingsContext.Provider value={value}>{children}</AppSettingsContext.Provider>
  )
}

export function useAppSettings(): AppSettingsContextValue {
  const context = useContext(AppSettingsContext)
  if (!context) {
    throw new Error('useAppSettings must be used within AppSettingsProvider')
  }
  return context
}

export function useApplicationName(): string {
  return useAppSettings().applicationName
}
