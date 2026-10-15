import { useEffect, useState, type ReactNode } from 'react'

export type WorkspacePdfBodyRenderer = (documentId: number) => ReactNode

let renderer: WorkspacePdfBodyRenderer | null = null
const listeners = new Set<() => void>()

export function registerWorkspacePdfBody(next: WorkspacePdfBodyRenderer) {
  renderer = next
  for (const listener of listeners) {
    listener()
  }
}

export function useWorkspacePdfBody(): WorkspacePdfBodyRenderer | null {
  const [version, setVersion] = useState(0)

  useEffect(() => {
    const listener = () => setVersion((current) => current + 1)
    listeners.add(listener)
    return () => {
      listeners.delete(listener)
    }
  }, [])

  void version
  return renderer
}
