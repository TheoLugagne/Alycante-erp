import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'
import './budgetUi';

export const pageDefinition = {
  id: 'budget.recurring.payment.list',
  name: 'Paiements cycliques',
  type: 'list',
  model: 'budget.recurring.payment',
  path: '/budget/recurring-payments',
  fields: [
    'name',
    'kind',
    'amount',
    'account_id',
    'envelope_id',
    'frequency',
    'next_due_date',
    'auto_generate',
    'active',
  ],
  search: {
    name: 'ilike',
    kind: '=',
    account_id: '=',
    envelope_id: '=',
    frequency: '=',
    active: '=',
  },
} as const

export default function RecurringPaymentList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
