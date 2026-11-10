import { createContext, useContext, useMemo, type ReactNode } from 'react'
import type { PageDefinition } from './types'

const PagePathsContext = createContext<Map<string, string>>(new Map())
const CreatePathsContext = createContext<Map<string, string>>(new Map())
const CreatePagesContext = createContext<Map<string, PageDefinition>>(new Map())
const ListPagesContext = createContext<Map<string, PageDefinition>>(new Map())
const PagesContext = createContext<PageDefinition[]>([])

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

  const createPagesByModel = useMemo(() => {
    const map = new Map<string, PageDefinition>()
    for (const page of pages) {
      if (!page.model || page.type !== 'form' || !page.path.endsWith('/new')) {
        continue
      }
      if (!map.has(page.model)) {
        map.set(page.model, page)
      }
    }
    for (const page of pages) {
      if (!page.model || page.type !== 'form' || !page.path.includes('/:')) {
        continue
      }
      if (map.has(page.model)) {
        continue
      }
      map.set(page.model, {
        ...page,
        path: page.path.replace(/\/:[^/]+(\/edit)?$/, '/new'),
      })
    }
    return map
  }, [pages])

  const createPathsByModel = useMemo(() => {
    const map = new Map<string, string>()
    for (const [model, page] of createPagesByModel) {
      map.set(model, page.path)
    }
    return map
  }, [createPagesByModel])

  const listPagesByModel = useMemo(() => {
    const map = new Map<string, PageDefinition>()
    for (const page of pages) {
      if (!page.model) {
        continue
      }
      if (page.type !== 'list' && page.type !== 'kanban' && page.type !== 'calendar') {
        continue
      }
      if (!map.has(page.model)) {
        map.set(page.model, page)
      }
    }
    return map
  }, [pages])

  return (
    <PagePathsContext.Provider value={detailPathsByModel}>
      <CreatePathsContext.Provider value={createPathsByModel}>
        <CreatePagesContext.Provider value={createPagesByModel}>
          <ListPagesContext.Provider value={listPagesByModel}>
            <PagesContext.Provider value={pages}>{children}</PagesContext.Provider>
          </ListPagesContext.Provider>
        </CreatePagesContext.Provider>
      </CreatePathsContext.Provider>
    </PagePathsContext.Provider>
  )
}

export function useDetailPathForModel(modelName: string | null | undefined): string | undefined {
  const map = useContext(PagePathsContext)
  if (!modelName) {
    return undefined
  }
  return map.get(modelName)
}

export function useCreatePathForModel(modelName: string | null | undefined): string | undefined {
  const map = useContext(CreatePathsContext)
  if (!modelName) {
    return undefined
  }
  return map.get(modelName)
}

export function useCreatePageForModel(
  modelName: string | null | undefined,
): PageDefinition | undefined {
  const map = useContext(CreatePagesContext)
  if (!modelName) {
    return undefined
  }
  return map.get(modelName)
}

export function usePages(): PageDefinition[] {
  return useContext(PagesContext)
}

export function useListPageForModel(
  modelName: string | null | undefined,
): PageDefinition | undefined {
  const map = useContext(ListPagesContext)
  if (!modelName) {
    return undefined
  }
  return map.get(modelName)
}

export function detailUrlForRecord(detailPath: string, recordId: number | string): string {
  return detailPath.replace(':id', String(recordId))
}
