import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.form',
  name: 'Contact Form',
  description: 'Contact Form',
  type: 'form',
  model: 'demo.contact',
  path: '/demo/contacts/:id',
  fields: ['name', 'email', 'phone', 'notes', 'bio_html', 'bio_md'],
} as const

export default function ContactForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
