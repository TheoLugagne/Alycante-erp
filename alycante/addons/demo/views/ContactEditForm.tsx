import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.edit',
  name: 'Edit Contact',
  type: 'form',
  model: 'demo.contact',
  path: '/demo/contacts/:id/edit',
  fields: ['name', 'email', 'phone', 'notes', 'bio_html', 'bio_md'],
} as const

export default function ContactEditForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
