import { ModelFormPage } from '@/core/ModelFormPage'
import { reloadApp } from '@/core/reloadApp'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.pages.form',
  name: 'Edit Page',
  description: 'Edit page configuration overrides',
  type: 'form',
  model: 'core.page',
  path: '/core/pages/:id',
  fields: [
    'name',
    'path',
    'fields_config',
    'search_config',
    'actions_config',
    'api_prefix',
    'api_route',
  ],
} as const

export default function PageForm({ page }: AddonPageProps) {
  return (
    <ModelFormPage
      page={page}
      afterSave={() => {
        reloadApp()
      }}
    />
  )
}
