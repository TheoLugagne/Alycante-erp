import { useMemo, type ReactNode } from 'react'
import { applyPatches } from './applyPatches'
import { useViewPatchContext } from './ViewPatchProvider'

export interface ViewPatchApplierProps {
  children: ReactNode
}

export function ViewPatchApplier({ children }: ViewPatchApplierProps) {
  const { patches, activeSectionId, isPatchVisible } = useViewPatchContext()

  return useMemo(
    () => applyPatches(children, patches, { activeSectionId, isPatchVisible }),
    [activeSectionId, children, isPatchVisible, patches],
  )
}
