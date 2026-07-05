import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.detail',
  type: 'detail',
  model: 'demo.contact',
  path: '/demo/contacts/:id',
  fields: ['name', 'email'],
} as const

export default function ContactDetail({ page }: AddonPageProps) {
  return <ModelDetailPage page={page} />
}
