import type { PageExtensionModule } from './types'

export interface PageExtensionCandidate {
  pageId: string
  inherit: string
  addon: string
  sequence: number
  viewPatches?: PageExtensionModule['viewPatches']
  module: Record<string, unknown>
}

export function resolveRootPageId(
  pageId: string,
  inheritByPageId: ReadonlyMap<string, string>,
  visiting: Set<string> = new Set(),
): string {
  const inherit = inheritByPageId.get(pageId)
  if (inherit === undefined) {
    return pageId
  }
  if (visiting.has(pageId)) {
    console.warn(`Circular page inheritance detected involving ${JSON.stringify(pageId)}.`)
    return pageId
  }
  visiting.add(pageId)
  return resolveRootPageId(inherit, inheritByPageId, visiting)
}

export function extensionDepth(
  pageId: string,
  inheritByPageId: ReadonlyMap<string, string>,
): number {
  let depth = 0
  let current: string | undefined = pageId
  const visiting = new Set<string>()

  while (current !== undefined) {
    const inherit = inheritByPageId.get(current)
    if (inherit === undefined) {
      break
    }
    if (visiting.has(current)) {
      console.warn(`Circular page inheritance detected involving ${JSON.stringify(current)}.`)
      break
    }
    visiting.add(current)
    depth += 1
    current = inherit
  }

  return depth
}

export function comparePageExtensions(
  left: PageExtensionModule,
  right: PageExtensionModule,
): number {
  if (left.depth !== right.depth) {
    return left.depth - right.depth
  }
  if (left.sequence !== right.sequence) {
    return left.sequence - right.sequence
  }
  const addonOrder = left.addon.localeCompare(right.addon)
  if (addonOrder !== 0) {
    return addonOrder
  }
  return left.pageId.localeCompare(right.pageId)
}

export function resolveTransitivePageExtensions(
  candidates: readonly PageExtensionCandidate[],
  parentPageId: string,
): PageExtensionModule[] {
  const inheritByPageId = new Map(
    candidates.map((candidate) => [candidate.pageId, candidate.inherit]),
  )

  return candidates
    .filter(
      (candidate) =>
        resolveRootPageId(candidate.pageId, inheritByPageId) === parentPageId,
    )
    .map((candidate) => ({
      ...candidate,
      depth: extensionDepth(candidate.pageId, inheritByPageId),
    }))
    .sort(comparePageExtensions)
}
