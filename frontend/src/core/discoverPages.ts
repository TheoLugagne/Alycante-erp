import { lazy, type ComponentType, type LazyExoticComponent, type ReactNode } from 'react'
import { getPageModuleLoader } from '../generated/addonModules'
import { fetchPages } from './api'
import { wrapPageWithExtensions } from './wrapPageWithExtensions'
import type { AddonPageProps, PageDefinition } from './types'

export interface DiscoveredPage {
  page: PageDefinition
  Component: LazyExoticComponent<ComponentType<AddonPageProps>>
}

function routeSpecificity(path: string): number {
  return (path.match(/:[^/]+/g) ?? []).length
}

function comparePagePaths(left: string, right: string): number {
  const leftSpecificity = routeSpecificity(left)
  const rightSpecificity = routeSpecificity(right)
  if (leftSpecificity !== rightSpecificity) {
    return leftSpecificity - rightSpecificity
  }
  return left.localeCompare(right)
}

export async function discoverPages(): Promise<DiscoveredPage[]> {
  const apiPages = await fetchPages()
  const discovered: DiscoveredPage[] = []

  for (const page of apiPages) {
    if (!page.component) {
      console.warn(`Page ${page.page_id} has no component; skipping.`)
      continue
    }

    const loader = getPageModuleLoader(page.addon, page.component)
    if (!loader) {
      console.warn(`No TSX module for ${page.addon}/${page.component}; skipping.`)
      continue
    }

    discovered.push({
      page,
      Component: lazy(async () => {
        const loaded = (await loader()) as {
          default: (props: AddonPageProps) => ReactNode
          pageDefinition?: { deferViewPatching?: boolean }
        }
        return {
          default: wrapPageWithExtensions(loaded.default, {
            deferViewPatching: loaded.pageDefinition?.deferViewPatching === true,
          }),
        }
      }),
    })
  }

  return discovered.sort((left, right) =>
    comparePagePaths(left.page.path, right.page.path),
  )
}
