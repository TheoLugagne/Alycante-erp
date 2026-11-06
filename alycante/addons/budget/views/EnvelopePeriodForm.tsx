import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'budget.envelope.period.form',
  name: 'Période',
  type: 'form',
  model: 'budget.envelope.period',
  path: '/budget/envelope-periods/:id',
  fields: [
    { name: 'name', pos: 'full' },
    { name: 'envelope_id', pos: 'full' },
    { name: 'date_start', pos: 'left' },
    { name: 'date_end', pos: 'right' },
    { name: 'amount_planned', pos: 'left' },
    { name: 'amount_actual', pos: 'right' },
    { name: 'amount_remaining', pos: 'left' },
    { name: 'consumption_percent', pos: 'right' },
  ],
} as const

export default function EnvelopePeriodForm({ page }: AddonPageProps) {
  return <ModelFormPage page={page} />
}
