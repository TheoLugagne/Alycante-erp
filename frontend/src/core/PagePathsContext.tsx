import { createContext, useContext, useMemo, type ReactNode } from 'react'
import type { PageDefinition } from './types'

const PagePathsContext = createContext<Map<string, string>>(new Map())

export function PagePathsProvider({
  pages,
  children,
}: {
  pages: PageDefinition[]
  children: ReactNode
}) {
  const detailPathsByModel = useMemo(() => {
    const map = new Map<string, string>()
    for (const page of pages) {
      if (!page.model) {
        continue
      }
      if (page.type !== 'form') {
        continue
      }
      if (page.path.includes('/new') || page.path.includes('/edit')) {
        continue
      }
      if (!map.has(page.model)) {
        map.set(page.model, page.path)
      }
    }
    return map
  }, [pages])

  return (
    <PagePathsContext.Provider value={detailPathsByModel}>{children}</PagePathsContext.Provider>
  )
}

export function useDetailPathForModel(modelName: string | null | undefined): string | undefined {
  const map = useContext(PagePathsContext)
  if (!modelName) {
    return undefined
  }
  return map.get(modelName)
}

export function detailUrlForRecord(detailPath: string, recordId: number | string): string {
  return detailPath.replace(':id', String(recordId))
}
