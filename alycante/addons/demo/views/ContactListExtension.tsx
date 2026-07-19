import { Trans } from 'react-i18next'
import type { ViewPatch } from '@/core/viewInheritance'

export const pageDefinition = {
  id: 'demo.contact.list.banner',
  inherit: 'demo.contact.list',
} as const

export const viewPatches = [
  {
    target: "//table[contains(@class,'model-table')]",
    position: 'before',
    component: 'Banner',
  },
] as const satisfies readonly ViewPatch[]

export function Banner() {
  return (
    <p className="page-status">
      <Trans
        i18nKey="demo.extensionBanner"
        components={{
          1: <code />,
          2: <code />,
        }}
      />
    </p>
  )
}
