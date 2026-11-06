import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'
import './budgetUi'

export const pageDefinition = {
  id: 'budget.envelope.period.list',
  name: 'Périodes',
  type: 'list',
  model: 'budget.envelope.period',
  path: '/budget/envelope-periods',
  fields: [
    'name',
    'envelope_id',
    'date_start',
    'date_end',
    'amount_planned',
    'amount_actual',
    'amount_remaining',
    { name: 'consumption_percent', widget: 'budget_progress' },
  ],
  search: {
    name: 'ilike',
    envelope_id: '=',
    date_start: '=',
  },
} as const

export default function EnvelopePeriodList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
