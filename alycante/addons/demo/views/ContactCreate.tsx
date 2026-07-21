import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.create',
  name: 'New Contact',
  type: 'form',
  model: 'demo.contact',
  path: '/demo/contacts/new',
  fields: ['name', 'email', 'phone', 'notes', 'bio_html', 'bio_md'],
} as const

export default function ContactCreate({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
