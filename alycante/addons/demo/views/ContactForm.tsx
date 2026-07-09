import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.detail',
  type: 'form',
  model: 'demo.contact',
  path: '/demo/contacts/:id',
  fields: ['name', 'email'],
} as const

export default function ContactForm({ page }: AddonPageProps) {
  return <ModelDetailPage page={page} />
}
