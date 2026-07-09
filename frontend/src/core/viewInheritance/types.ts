import type { ComponentType } from 'react'

export type ViewPatchPosition =
  | 'inside'
  | 'before'
  | 'after'
  | 'replace'
  | 'remove'
  | 'attributes'

/** Declarative patch exported from an extension view module. */
export interface ViewPatch {
  /** XPath-like selector for the node to patch (e.g. `//table[contains(@class,'model-table')]`). */
  target: string
  position: ViewPatchPosition
  sequence?: number
  sectionId?: string
  label?: string
  group?: string
  groupLabel?: string
  /** Named export from the extension module; default export when omitted. */
  component?: string
  attributes?: Record<string, unknown>
}

/** Loaded extension module with resolved metadata for patch application. */
export interface PageExtensionModule {
  pageId: string
  addon: string
  /** Direct parent page id from the extension's `pageDefinition.inherit`. */
  inherit: string
  sequence: number
  /** Number of inheritance hops from this extension to the root base page. */
  depth: number
  viewPatches?: readonly ViewPatch[]
  module: Record<string, unknown>
}

/** Patch enriched with extension identity and a resolved React component. */
export interface ResolvedViewPatch extends ViewPatch {
  pageId: string
  addon: string
  Component?: ComponentType
}

export interface ViewPatchApplyContext {
  pageId: string
  activeSectionId: string | null
  isPatchVisible: (patch: ResolvedViewPatch) => boolean
}

export interface ViewPatchContextValue extends ViewPatchApplyContext {
  patches: ResolvedViewPatch[]
}
