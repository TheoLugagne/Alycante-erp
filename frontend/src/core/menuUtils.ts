import type { MenuNode } from './types'

function matchesPath(menuPath: string | undefined, pathname: string): boolean {
  if (!menuPath) {
    return false
  }
  return pathname === menuPath || pathname.startsWith(`${menuPath}/`)
}

function containsPath(node: MenuNode, pathname: string): boolean {
  if (matchesPath(node.frontend_path, pathname)) {
    return true
  }
  return node.children.some((child) => containsPath(child, pathname))
}

export function findActiveModule(menus: MenuNode[], pathname: string): MenuNode | null {
  for (const node of menus) {
    if (containsPath(node, pathname)) {
      return node
    }
  }
  return null
}

export function moduleMenuItems(menus: MenuNode[], pathname: string): MenuNode[] {
  const activeModule = findActiveModule(menus, pathname)
  return activeModule?.children ?? []
}

export function firstNavigablePath(menus: MenuNode[]): string | null {
  for (const node of menus) {
    const path = firstNavigablePathInNode(node)
    if (path) {
      return path
    }
  }
  return null
}

export function firstNavigablePathInNode(node: MenuNode): string | null {
  if (node.frontend_path) {
    return node.frontend_path
  }
  return firstNavigablePath(node.children)
}

export interface ModuleEntry {
  entry_id: string
  name: string
  path: string
  menuItems: MenuNode[]
}

export function modulesFromMenus(menus: MenuNode[]): ModuleEntry[] {
  return menus
    .map((node) => {
      const path = firstNavigablePathInNode(node)
      if (!path) {
        return null
      }
      return {
        entry_id: node.entry_id,
        name: node.name,
        path,
        menuItems: collectLeafMenus(node),
      }
    })
    .filter((entry): entry is ModuleEntry => entry !== null)
}

function collectLeafMenus(node: MenuNode): MenuNode[] {
  const leaves: MenuNode[] = []
  if (node.frontend_path) {
    leaves.push(node)
  }
  for (const child of node.children) {
    leaves.push(...collectLeafMenus(child))
  }
  return leaves
}
