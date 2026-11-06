import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'budget.transaction.form',
  name: 'Transaction',
  type: 'form',
  model: 'budget.transaction',
  path: '/budget/transactions/:id',
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'date', pos: 'left' },
    { name: 'amount', pos: 'right' },
    { name: 'kind', pos: 'left' },
    { name: 'account_id', pos: 'right' },
    {
      name: 'counterpart_account_id',
      pos: 'left',
      domain: [['id', '!=', { ref: 'account_id' }]],
    },
    { name: 'envelope_id', pos: 'right' },
    { name: 'envelope_period_id', pos: 'left' },
    { name: 'signed_amount', pos: 'right' },
    { name: 'recurring_payment_id', pos: 'full' },
    { name: 'note', pos: 'full' },
  ],
} as const

export default function TransactionForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
