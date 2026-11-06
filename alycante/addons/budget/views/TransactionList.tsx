import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'
import './budgetUi'

export const pageDefinition = {
  id: 'budget.transaction.list',
  name: 'Transactions',
  type: 'list',
  model: 'budget.transaction',
  path: '/budget/transactions',
  fields: [
    'date',
    'name',
    'kind',
    'amount',
    'account_id',
    'counterpart_account_id',
    'envelope_id',
    { name: 'signed_amount', widget: 'budget_signed' },
  ],
  search: {
    name: 'ilike',
    date: '=',
    account_id: '=',
    envelope_id: '=',
    kind: '=',
    counterpart_account_id: '=',
  },
} as const

export default function TransactionList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
