import { createContext, useContext, type ReactNode } from 'react'

const ModelContext = createContext<{ id: string | null, name: string | null }>({ id: null, name: null })

interface ModelProviderProps {
  id: string // slug
  name: string // human-readable name
  children: ReactNode
}

export function ModelProvider({ id, name, children }: ModelProviderProps) {
  return <ModelContext.Provider value={{ id, name }}>{children}</ModelContext.Provider>
}

export function useModel(): { id: string | null, name: string | null } {
  return useContext(ModelContext)
}

export function pageTitle({ name }: { name: string }): string {
  return name
}