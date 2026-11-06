import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'
import './budgetUi'

export const pageDefinition = {
  id: 'budget.envelope.list',
  name: 'Enveloppes',
  type: 'list',
  model: 'budget.envelope',
  path: '/budget/envelopes',
  fields: [
    'name',
    'kind',
    'periodicity',
    'amount_planned',
    'current_actual',
    'current_remaining',
    { name: 'current_percent', widget: 'budget_progress' },
    'active',
  ],
  search: {
    name: 'ilike',
    kind: '=',
    periodicity: '=',
    active: '=',
  },
} as const

export default function EnvelopeList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
