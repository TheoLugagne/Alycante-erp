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
    {name: 'name', pos: 'full'},
    {name: 'path', pos: 'full'},
    {name: 'fields_config', pos: 'left'},
    {name: 'search_config', pos: 'right'},
    {name: 'actions_config', pos: 'full'},
    {name: 'api_prefix', pos: 'left'},
    {name: 'api_route', pos: 'right'},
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
