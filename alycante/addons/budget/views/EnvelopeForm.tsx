import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'budget.envelope.form',
  name: 'Enveloppe',
  type: 'form',
  model: 'budget.envelope',
  path: '/budget/envelopes/:id',
  tabs: [
    { id: 'budget.envelope.form.tab.periods', label: 'Périodes', sequence: 10 },
  ],
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'kind', pos: 'left' },
    { name: 'periodicity', pos: 'right' },
    { name: 'amount_planned', pos: 'left' },
    { name: 'color', pos: 'right' },
    { name: 'start_date', pos: 'left' },
    { name: 'end_date', pos: 'right' },
    { name: 'current_actual', pos: 'left' },
    { name: 'current_remaining', pos: 'right' },
    { name: 'current_percent', pos: 'left' },
    { name: 'active', pos: 'right' },
    {
      name: 'period_ids',
      widget: 'one2many_list',
      options: { edit: 'readonly' },
      tab: 'budget.envelope.form.tab.periods',
    },
  ],
} as const

export default function EnvelopeForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
