import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'demo.contact.list',
  name: 'Contacts',
  type: 'list',
  model: 'demo.contact',
  path: '/demo/contacts',
  fields: ['name', 'email'],
  search: { name: 'ilike' },
} as const

export default function ContactList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
