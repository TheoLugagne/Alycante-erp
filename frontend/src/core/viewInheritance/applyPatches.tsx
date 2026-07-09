import {
  Children,
  Fragment,
  cloneElement,
  createElement,
  isValidElement,
  type ReactElement,
  type ReactNode,
} from 'react'
import type {
  PageExtensionModule,
  ResolvedViewPatch,
  ViewPatch,
  ViewPatchApplyContext,
} from './types'

const DEFAULT_PATCH_SEQUENCE = 10

type Predicate =
  | { kind: 'id'; value: string }
  | { kind: 'classContains'; token: string }
  | { kind: 'dataView'; value: string }

interface XpathStep {
  name: string
  isComponent: boolean
  predicates: Predicate[]
}

interface ElementLocation {
  element: ReactElement
  path: number[]
}

export interface ApplyPatchesOptions {
  activeSectionId?: string | null
  isPatchVisible?: ViewPatchApplyContext['isPatchVisible']
}

function compareResolvedPatches(
  left: ResolvedViewPatch,
  right: ResolvedViewPatch,
): number {
  const leftSequence = left.sequence ?? DEFAULT_PATCH_SEQUENCE
  const rightSequence = right.sequence ?? DEFAULT_PATCH_SEQUENCE
  if (leftSequence !== rightSequence) {
    return leftSequence - rightSequence
  }
  const addonOrder = left.addon.localeCompare(right.addon)
  if (addonOrder !== 0) {
    return addonOrder
  }
  return left.pageId.localeCompare(right.pageId)
}

export function resolveComponentFromModule(
  module: Record<string, unknown>,
  componentName?: string,
): ResolvedViewPatch['Component'] {
  if (componentName) {
    const namedExport = module[componentName]
    if (typeof namedExport === 'function') {
      return namedExport as ResolvedViewPatch['Component']
    }
    return undefined
  }

  const defaultExport = module.default
  if (typeof defaultExport === 'function') {
    return defaultExport as ResolvedViewPatch['Component']
  }
  return undefined
}

export function shouldResolvePatchComponent(patch: ViewPatch): boolean {
  if (patch.component) {
    return true
  }
  return isSectionScopedTarget(patch.target)
}

export function resolveExtensionPatches(
  extensions: PageExtensionModule[],
): ResolvedViewPatch[] {
  const resolved: ResolvedViewPatch[] = []

  for (const extension of extensions) {
    for (const patch of extension.viewPatches ?? []) {
      resolved.push({
        ...patch,
        pageId: extension.pageId,
        addon: extension.addon,
        sequence: patch.sequence ?? extension.sequence ?? DEFAULT_PATCH_SEQUENCE,
        Component: shouldResolvePatchComponent(patch)
          ? resolveComponentFromModule(extension.module, patch.component)
          : undefined,
      })
    }
  }

  return resolved.sort(compareResolvedPatches)
}

export function isSectionScopedTarget(target: string): boolean {
  return target.includes('content') || target.includes('panels')
}

/** @deprecated Anchor ids are replaced by xpath targets; use {@link isSectionScopedTarget}. */
export function isSectionScopedAnchor(anchorId: string): boolean {
  return anchorId.includes('.content.') || anchorId.endsWith('.panels')
}

export function createDefaultPatchVisibility(
  activeSectionId: string | null,
): ViewPatchApplyContext['isPatchVisible'] {
  return (patch) => {
    if (!patch.sectionId) {
      return true
    }
    if (!isSectionScopedTarget(patch.target)) {
      return true
    }
    if (activeSectionId === null) {
      return true
    }
    return patch.sectionId === activeSectionId
  }
}

function isComponentName(name: string): boolean {
  return /^[A-Z]/.test(name)
}

function parsePredicate(raw: string): Predicate | null {
  const idMatch = raw.match(/^@id=['"]([^'"]+)['"]$/)
  if (idMatch) {
    return { kind: 'id', value: idMatch[1] }
  }

  const dataViewMatch = raw.match(/^@data-view=['"]([^'"]+)['"]$/)
  if (dataViewMatch) {
    return { kind: 'dataView', value: dataViewMatch[1] }
  }

  const classMatch = raw.match(/^contains\(@class,['"]([^'"]+)['"]\)$/)
  if (classMatch) {
    return { kind: 'classContains', token: classMatch[1] }
  }

  return null
}

function parseTarget(target: string): { steps: XpathStep[] } | { error: string } {
  if (!target.startsWith('//')) {
    return { error: `Target must start with //: ${target}` }
  }

  const segments = target.split('//').filter(Boolean)
  if (segments.length === 0) {
    return { error: `Empty target: ${target}` }
  }

  const steps: XpathStep[] = []

  for (const segment of segments) {
    const bracketIndex = segment.indexOf('[')
    const name = bracketIndex === -1 ? segment : segment.slice(0, bracketIndex)
    const predicatePart = bracketIndex === -1 ? '' : segment.slice(bracketIndex)

    if (!name) {
      return { error: `Missing element name in segment: ${segment}` }
    }

    const isComponent = isComponentName(name)
    const predicates: Predicate[] = []

    if (predicatePart) {
      if (isComponent) {
        return { error: `Predicates on component nodes are not supported: ${segment}` }
      }

      const predicateMatches = predicatePart.matchAll(/\[([^\]]+)\]/g)
      for (const match of predicateMatches) {
        const predicate = parsePredicate(match[1].trim())
        if (!predicate) {
          return { error: `Unsupported predicate: ${match[1]}` }
        }
        predicates.push(predicate)
      }
    }

    steps.push({ name, isComponent, predicates })
  }

  for (let index = 0; index < steps.length - 1; index += 1) {
    if (steps[index].isComponent) {
      return {
        error: `Cannot traverse inside component "${steps[index].name}": ${target}`,
      }
    }
  }

  return { steps }
}

function getNodeInfo(element: ReactElement): { name: string; isComponent: boolean } {
  const type = element.type

  if (typeof type === 'string') {
    return { name: type, isComponent: false }
  }

  if (type === Fragment) {
    return { name: 'Fragment', isComponent: false }
  }

  if (typeof type === 'function') {
    const componentType = type as { name?: string; displayName?: string }
    return {
      name: componentType.displayName ?? componentType.name ?? 'Anonymous',
      isComponent: true,
    }
  }

  if (typeof type === 'object' && type !== null) {
    const objectType = type as {
      displayName?: string
      render?: { name?: string; displayName?: string }
    }
    return {
      name:
        objectType.displayName ??
        objectType.render?.displayName ??
        objectType.render?.name ??
        'Anonymous',
      isComponent: true,
    }
  }

  return { name: 'Unknown', isComponent: false }
}

function getElementProps(element: ReactElement): Record<string, unknown> {
  return element.props as Record<string, unknown>
}

function getChildNodes(element: ReactElement): ReactNode[] {
  return Children.toArray((element.props as { children?: ReactNode }).children)
}

function classNameTokens(className: unknown): string[] {
  if (typeof className !== 'string') {
    return []
  }
  return className.split(/\s+/).filter(Boolean)
}

function matchesPredicates(element: ReactElement, predicates: Predicate[]): boolean {
  const props = getElementProps(element)

  for (const predicate of predicates) {
    switch (predicate.kind) {
      case 'id':
        if (props.id !== predicate.value) {
          return false
        }
        break
      case 'dataView':
        if (props['data-view'] !== predicate.value) {
          return false
        }
        break
      case 'classContains':
        if (!classNameTokens(props.className).includes(predicate.token)) {
          return false
        }
        break
      default: {
        const exhaustiveCheck: never = predicate
        throw new Error(`Unsupported predicate: ${exhaustiveCheck}`)
      }
    }
  }

  return true
}

function matchesStep(element: ReactElement, step: XpathStep): boolean {
  const nodeInfo = getNodeInfo(element)
  if (nodeInfo.name !== step.name || nodeInfo.isComponent !== step.isComponent) {
    return false
  }

  if (!step.isComponent && step.predicates.length > 0) {
    return matchesPredicates(element, step.predicates)
  }

  return true
}

function* walkElements(
  node: ReactNode,
  path: number[] = [],
): Generator<ElementLocation> {
  if (!isValidElement(node)) {
    return
  }

  const nodeInfo = getNodeInfo(node)

  if (node.type === Fragment) {
    const children = getChildNodes(node)
    for (let index = 0; index < children.length; index += 1) {
      yield* walkElements(children[index], [...path, index])
    }
    return
  }

  yield { element: node, path }

  if (!nodeInfo.isComponent) {
    const children = getChildNodes(node)
    for (let index = 0; index < children.length; index += 1) {
      yield* walkElements(children[index], [...path, index])
    }
  }
}

function findFirstDescendantMatch(
  parent: ReactElement,
  step: XpathStep,
  parentPath: number[],
): ElementLocation | null {
  const children = getChildNodes(parent)

  for (let index = 0; index < children.length; index += 1) {
    for (const location of walkElements(children[index], [...parentPath, index])) {
      if (matchesStep(location.element, step)) {
        return location
      }
    }
  }

  return null
}

function findFirstMatch(root: ReactElement, steps: XpathStep[]): ElementLocation | null {
  for (const location of walkElements(root)) {
    if (!matchesStep(location.element, steps[0])) {
      continue
    }

    let current = location

    let matched = true
    for (let stepIndex = 1; stepIndex < steps.length; stepIndex += 1) {
      const descendant = findFirstDescendantMatch(
        current.element,
        steps[stepIndex],
        current.path,
      )
      if (!descendant) {
        matched = false
        break
      }
      current = descendant
    }

    if (matched) {
      return current
    }
  }

  return null
}

function countMatches(root: ReactElement, steps: XpathStep[]): number {
  let count = 0

  for (const location of walkElements(root)) {
    if (!matchesStep(location.element, steps[0])) {
      continue
    }

    let current = location
    let matched = true

    for (let stepIndex = 1; stepIndex < steps.length; stepIndex += 1) {
      const descendant = findFirstDescendantMatch(
        current.element,
        steps[stepIndex],
        current.path,
      )
      if (!descendant) {
        matched = false
        break
      }
      current = descendant
    }

    if (matched) {
      count += 1
    }
  }

  return count
}

function getNodeAtPath(root: ReactElement, path: number[]): ReactElement {
  let current: ReactNode = root

  for (const index of path) {
    const element = current as ReactElement
    const children = getChildNodes(element)
    current = children[index]
  }

  return current as ReactElement
}

function replaceNodeAtPath(
  root: ReactElement,
  path: number[],
  replacement: ReactNode,
): ReactElement {
  if (path.length === 0) {
    return replacement as ReactElement
  }

  function updateAt(element: ReactElement, remainingPath: number[]): ReactElement {
    if (remainingPath.length === 1) {
      const children = getChildNodes(element)
      const nextChildren = [...children]
      nextChildren[remainingPath[0]] = replacement
      return cloneElement(element, {}, ...nextChildren)
    }

    const children = getChildNodes(element)
    const childIndex = remainingPath[0]
    const child = children[childIndex] as ReactElement
    const nextChildren = [...children]
    nextChildren[childIndex] = updateAt(child, remainingPath.slice(1))
    return cloneElement(element, {}, ...nextChildren)
  }

  return updateAt(root, path)
}

function updateParentChildren(
  root: ReactElement,
  path: number[],
  updater: (children: ReactNode[], childIndex: number) => ReactNode[],
): ReactElement {
  if (path.length === 0) {
    throw new Error('Cannot update parent children for the root node.')
  }

  const parentPath = path.slice(0, -1)
  const childIndex = path[path.length - 1]

  if (parentPath.length === 0) {
    const children = getChildNodes(root)
    return cloneElement(root, {}, ...updater(children, childIndex))
  }

  const parent = getNodeAtPath(root, parentPath)
  const updatedParent = replaceNodeAtPath(
    root,
    parentPath,
    cloneElement(parent, {}, ...updater(getChildNodes(parent), childIndex)),
  )

  return updatedParent
}

function insertSibling(
  root: ReactElement,
  path: number[],
  position: 'before' | 'after',
  sibling: ReactNode,
): ReactNode {
  if (path.length === 0) {
    return position === 'before' ? (
      <>
        {sibling}
        {root}
      </>
    ) : (
      <>
        {root}
        {sibling}
      </>
    )
  }

  const insertIndex = position === 'before' ? path[path.length - 1] : path[path.length - 1] + 1

  return updateParentChildren(root, path, (children, _childIndex) => {
    const nextChildren = [...children]
    nextChildren.splice(insertIndex, 0, sibling)
    return nextChildren
  })
}

function appendInside(
  root: ReactElement,
  path: number[],
  patchNode: ReactNode,
): ReactElement {
  const target = path.length === 0 ? root : getNodeAtPath(root, path)
  const nodeInfo = getNodeInfo(target)

  if (
    nodeInfo.isComponent &&
    (target.props as { children?: ReactNode }).children === undefined
  ) {
    console.warn(
      `View patch position "inside" on component without children: ${nodeInfo.name}`,
    )
  }

  const existingChildren = getChildNodes(target)
  const updatedTarget = cloneElement(target, {}, ...existingChildren, patchNode)
  return replaceNodeAtPath(root, path, updatedTarget)
}

function applyAttributes(
  root: ReactElement,
  path: number[],
  attributes?: Record<string, unknown>,
): ReactElement {
  if (!attributes) {
    return root
  }

  const target = path.length === 0 ? root : getNodeAtPath(root, path)
  const updatedTarget = cloneElement(
    target as ReactElement<Record<string, unknown>>,
    attributes,
  )
  return replaceNodeAtPath(root, path, updatedTarget)
}

function patchElementKey(patch: ResolvedViewPatch): string {
  return `${patch.addon}:${patch.pageId}:${patch.target}:${patch.position}`
}

function renderPatchComponent(patch: ResolvedViewPatch): ReactNode {
  if (!patch.Component) {
    return null
  }
  return createElement(patch.Component, { key: patchElementKey(patch) })
}

function applyPatchToTree(
  root: ReactElement,
  patch: ResolvedViewPatch,
  steps: XpathStep[],
): ReactElement {
  const matchCount = countMatches(root, steps)
  if (matchCount === 0) {
    console.warn(`View patch target matched 0 nodes: ${patch.target}`)
    return root
  }
  if (matchCount > 1) {
    console.warn(
      `View patch target matched ${matchCount} nodes, using first match: ${patch.target}`,
    )
  }

  const match = findFirstMatch(root, steps)
  if (!match) {
    return root
  }

  const patchNode = renderPatchComponent(patch)

  switch (patch.position) {
    case 'before':
      return insertSibling(root, match.path, 'before', patchNode) as ReactElement
    case 'after':
      return insertSibling(root, match.path, 'after', patchNode) as ReactElement
    case 'inside':
      return appendInside(root, match.path, patchNode)
    case 'replace':
      return replaceNodeAtPath(root, match.path, patchNode)
    case 'remove':
      return replaceNodeAtPath(root, match.path, null)
    case 'attributes':
      return applyAttributes(root, match.path, patch.attributes)
    default: {
      const exhaustiveCheck: never = patch.position
      throw new Error(`Unsupported view patch position: ${exhaustiveCheck}`)
    }
  }
}

export function applyPatches(
  root: ReactNode,
  patches: ResolvedViewPatch[],
  options: ApplyPatchesOptions = {},
): ReactNode {
  if (!isValidElement(root)) {
    return root
  }

  const isPatchVisible =
    options.isPatchVisible ??
    createDefaultPatchVisibility(options.activeSectionId ?? null)

  let result = root as ReactElement

  for (const patch of patches) {
    if (!isPatchVisible(patch)) {
      continue
    }

    const parsed = parseTarget(patch.target)
    if ('error' in parsed) {
      console.warn(`View patch target parse error: ${parsed.error}`)
      continue
    }

    result = applyPatchToTree(result, patch, parsed.steps)
  }

  return result
}
