import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'budget.recurring.payment.form',
  name: 'Paiement cyclique',
  type: 'form',
  model: 'budget.recurring.payment',
  path: '/budget/recurring-payments/:id',
  tabs: [
    { id: 'budget.recurring.payment.form.tab.transactions', label: 'Transactions', sequence: 10 },
  ],
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'kind', pos: 'left' },
    { name: 'amount', pos: 'right' },
    { name: 'account_id', pos: 'left' },
    {
      name: 'counterpart_account_id',
      pos: 'right',
      domain: [['id', '!=', { ref: 'account_id' }]],
    },
    { name: 'envelope_id', pos: 'left' },
    { name: 'frequency', pos: 'right' },
    { name: 'interval', pos: 'left' },
    { name: 'day_of_month', pos: 'right' },
    { name: 'start_date', pos: 'left' },
    { name: 'end_date', pos: 'right' },
    { name: 'next_due_date', pos: 'left' },
    { name: 'last_generated_date', pos: 'right' },
    { name: 'auto_generate', pos: 'left' },
    { name: 'active', pos: 'right' },
    {
      name: 'transaction_ids',
      widget: 'one2many_list',
      options: { edit: 'readonly' },
      tab: 'budget.recurring.payment.form.tab.transactions',
    },
  ],
} as const

export default function RecurringPaymentForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
