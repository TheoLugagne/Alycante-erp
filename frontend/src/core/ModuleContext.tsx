import { createContext, useContext, type ReactNode } from 'react'

const ModuleContext = createContext<{ id: string | null, name: string | null }>({ id: null, name: null })

interface ModuleProviderProps {
  id: string | null // slug
  name: string | null
  children: ReactNode
}

export function ModuleProvider({ id, name, children }: ModuleProviderProps) {
  return <ModuleContext.Provider value={{ id, name }}>{children}</ModuleContext.Provider>
}

export function useModule(): { id: string | null, name: string | null } {
  return useContext(ModuleContext)
}
