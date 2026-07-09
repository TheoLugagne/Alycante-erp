import { useEffect, useState, type ReactNode } from 'react'
import { loadPageExtensions } from '@/generated/addonModules'
import { ViewPatchApplier } from './ViewPatchApplier'
import { ViewPatchProvider } from './ViewPatchProvider'
import type { PageExtensionModule } from './types'

export interface ViewPatchPageShellProps {
  pageId: string
  children: ReactNode
  /** When true, the page applies its own patches (e.g. section-scoped Parameters). */
  deferPatching?: boolean
}

export function ViewPatchPageShell({
  pageId,
  children,
  deferPatching = false,
}: ViewPatchPageShellProps) {
  const [extensions, setExtensions] = useState<PageExtensionModule[]>([])

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        const loaded = await loadPageExtensions(pageId)
        if (!cancelled) {
          setExtensions(loaded)
        }
      } catch (err) {
        console.error(`Failed to load extensions for page ${pageId}:`, err)
      }
    }

    void load()
    return () => {
      cancelled = true
    }
  }, [pageId])

  return (
    <ViewPatchProvider pageId={pageId} extensions={extensions}>
      {deferPatching ? children : <ViewPatchApplier>{children}</ViewPatchApplier>}
    </ViewPatchProvider>
  )
}
