import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'
import './budgetUi'

export const pageDefinition = {
  id: 'budget.account.list',
  name: 'Comptes',
  type: 'list',
  model: 'budget.account',
  path: '/budget/accounts',
  fields: [
    'name',
    'account_type',
    'bank_name',
    'balance',
    'savings_goal',
    { name: 'savings_progress', widget: 'budget_progress' },
    'active',
  ],
  search: {
    name: 'ilike',
    account_type: '=',
    bank_name: 'ilike',
    active: '=',
  },
} as const

export default function AccountList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
