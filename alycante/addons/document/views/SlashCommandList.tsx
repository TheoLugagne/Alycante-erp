import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'document.slash.command.list',
  name: 'Slash Commands',
  type: 'list',
  model: 'document.slash.command',
  path: '/document/slash-commands',
  api_prefix: 'document/slash/commands',
  fields: ['sequence', 'title', 'target_content_type', 'editor_scope', 'action_type', 'action_key', 'active'],
  search: { title: 'ilike', action_key: 'ilike', keywords: 'ilike' },
} as const

export default function SlashCommandList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
