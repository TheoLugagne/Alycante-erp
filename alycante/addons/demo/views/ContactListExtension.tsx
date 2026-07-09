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
      Demo extension: this banner is injected via <code>viewPatches</code> targeting{' '}
      <code>//table[contains(@class,'model-table')]</code>.
    </p>
  )
}
