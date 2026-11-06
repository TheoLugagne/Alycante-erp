import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'budget.account.form',
  name: 'Compte',
  type: 'form',
  model: 'budget.account',
  path: '/budget/accounts/:id',
  tabs: [
    { id: 'budget.account.form.tab.transactions', label: 'Transactions', sequence: 10 },
  ],
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'account_type', pos: 'left' },
    { name: 'bank_name', pos: 'right' },
    { name: 'color', pos: 'left' },
    { name: 'initial_balance', pos:  'right' },
    { name: 'balance', pos: 'left' },
    { name: 'savings_goal', pos: 'right' },
    { name: 'savings_progress', pos: 'left' },
    { name: 'active', pos: 'right' },
    {
      name: 'transaction_ids',
      widget: 'one2many_list',
      options: { edit: 'readonly' },
      tab: 'budget.account.form.tab.transactions',
    },
  ],
} as const

export default function AccountForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
