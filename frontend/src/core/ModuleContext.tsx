import { createContext, useContext, type ReactNode } from 'react'

const ModuleContext = createContext<string | null>(null)

interface ModuleProviderProps {
  name: string | null
  children: ReactNode
}

export function ModuleProvider({ name, children }: ModuleProviderProps) {
  return <ModuleContext.Provider value={name}>{children}</ModuleContext.Provider>
}

export function useModuleName(): string | null {
  return useContext(ModuleContext)
}

export function pageTitle(moduleName: string | null, fallback?: string): string {
  return moduleName ?? fallback ?? ''
}
