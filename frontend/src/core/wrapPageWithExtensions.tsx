import type { ComponentType, ReactNode } from 'react'
import { ViewPatchPageShell } from './viewInheritance'
import type { AddonPageProps } from './types'

export interface WrapPageWithExtensionsOptions {
  deferViewPatching?: boolean
}

export function wrapPageWithExtensions(
  PageComponent: (props: AddonPageProps) => ReactNode,
  options: WrapPageWithExtensionsOptions = {},
): ComponentType<AddonPageProps> {
  function PageWithExtensions(props: AddonPageProps) {
    // Invoke the page so patches see its returned tree (for example ModelListPage),
    // which the shell cannot observe through a component boundary.
    const rendered = PageComponent(props)
    return (
      <ViewPatchPageShell
        pageId={props.page.page_id}
        deferPatching={options.deferViewPatching}
      >
        {rendered}
      </ViewPatchPageShell>
    )
  }

  return PageWithExtensions
}
