import { useEffect, useState, type ComponentType } from 'react'

interface WorkspaceBrowserAction {
  id: string
  Component: ComponentType
}

const actions: WorkspaceBrowserAction[] = []
const listeners = new Set<() => void>()

function notify() {
  for (const listener of listeners) {
    listener()
  }
}

export function registerWorkspaceBrowserAction(id: string, Component: ComponentType) {
  const next = { id, Component }
  const index = actions.findIndex((action) => action.id === id)
  if (index >= 0) {
    actions[index] = next
  } else {
    actions.push(next)
  }
  notify()
}

export function useWorkspaceBrowserActions(): readonly WorkspaceBrowserAction[] {
  const [version, setVersion] = useState(0)

  useEffect(() => {
    const listener = () => setVersion((current) => current + 1)
    listeners.add(listener)
    return () => {
      listeners.delete(listener)
    }
  }, [])

  void version
  return actions
}
