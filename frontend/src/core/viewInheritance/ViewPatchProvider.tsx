import {
  createContext,
  useContext,
  useMemo,
  type ReactNode,
} from 'react'
import {
  createDefaultPatchVisibility,
  resolveExtensionPatches,
} from './applyPatches'
import type {
  PageExtensionModule,
  ResolvedViewPatch,
  ViewPatchContextValue,
} from './types'

const ViewPatchContext = createContext<ViewPatchContextValue | null>(null)

export interface ViewPatchProviderProps {
  pageId: string
  extensions?: PageExtensionModule[]
  patches?: ResolvedViewPatch[]
  activeSectionId?: string | null
  children: ReactNode
}

export function ViewPatchProvider({
  pageId,
  extensions = [],
  patches,
  activeSectionId = null,
  children,
}: ViewPatchProviderProps) {
  const resolvedPatches = useMemo(
    () => patches ?? resolveExtensionPatches(extensions),
    [extensions, patches],
  )

  const isPatchVisible = useMemo(
    () => createDefaultPatchVisibility(activeSectionId),
    [activeSectionId],
  )

  const value = useMemo<ViewPatchContextValue>(
    () => ({
      pageId,
      activeSectionId,
      patches: resolvedPatches,
      isPatchVisible,
    }),
    [activeSectionId, isPatchVisible, pageId, resolvedPatches],
  )

  return (
    <ViewPatchContext.Provider value={value}>{children}</ViewPatchContext.Provider>
  )
}

export function useViewPatchContext(): ViewPatchContextValue {
  const context = useContext(ViewPatchContext)
  if (!context) {
    throw new Error('useViewPatchContext must be used within ViewPatchProvider.')
  }
  return context
}

export function useOptionalViewPatchContext(): ViewPatchContextValue | null {
  return useContext(ViewPatchContext)
}
