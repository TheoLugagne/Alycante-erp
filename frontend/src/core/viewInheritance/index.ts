export {
  applyPatches,
  createDefaultPatchVisibility,
  isSectionScopedAnchor,
  isSectionScopedTarget,
  resolveComponentFromModule,
  resolveExtensionPatches,
} from './applyPatches'
export type { ApplyPatchesOptions } from './applyPatches'
export { ViewPatchApplier } from './ViewPatchApplier'
export { ViewPatchPageShell } from './ViewPatchPageShell'
export {
  ViewPatchProvider,
  useOptionalViewPatchContext,
  useViewPatchContext,
} from './ViewPatchProvider'
export type {
  PageExtensionModule,
  ResolvedViewPatch,
  ViewPatch,
  ViewPatchApplyContext,
  ViewPatchContextValue,
  ViewPatchPosition,
} from './types'
