import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'document.slash.command.form',
  name: 'Slash Command',
  type: 'form',
  model: 'document.slash.command',
  path: '/document/slash-commands/:id',
  api_prefix: 'document/slash/commands',
  fields: [
    'title',
    'description',
    'keywords',
    'target_content_type',
    'action_key',
    'sequence',
    'active',
  ],
} as const

export default function SlashCommandForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
