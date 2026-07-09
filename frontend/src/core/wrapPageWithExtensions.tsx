import type { ComponentType } from 'react'
import { ViewPatchPageShell } from './viewInheritance'
import type { AddonPageProps } from './types'

export interface WrapPageWithExtensionsOptions {
  deferViewPatching?: boolean
}

export function wrapPageWithExtensions(
  PageComponent: ComponentType<AddonPageProps>,
  options: WrapPageWithExtensionsOptions = {},
): ComponentType<AddonPageProps> {
  function PageWithExtensions(props: AddonPageProps) {
    return (
      <ViewPatchPageShell
        pageId={props.page.page_id}
        deferPatching={options.deferViewPatching}
      >
        <PageComponent {...props} />
      </ViewPatchPageShell>
    )
  }

  return PageWithExtensions
}
