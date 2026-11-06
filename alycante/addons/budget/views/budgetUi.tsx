import type { CSSProperties } from 'react'
import { useTranslation } from 'react-i18next'
import { FloatField } from '@/core/fields/Float'
import { parseRelationalRef } from '@/core/fields/parseValues'
import { registerFieldWidget } from '@/core/fields/registry'
import type { FieldSnippetProps } from '@/core/fields/types'

const EUR = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' })

export type BudgetKind = 'expense' | 'income' | 'transfer'

export function formatMoney(value: number): string {
  return EUR.format(value)
}

export function clampPercent(value: number): number {
  if (!Number.isFinite(value)) {
    return 0
  }
  return Math.min(100, Math.max(0, value))
}

export function cssVars(vars: Record<string, string | number>): CSSProperties {
  return vars as CSSProperties
}

export function swatchStyle(color: string | null | undefined): CSSProperties | undefined {
  if (!color) {
    return undefined
  }
  return cssVars({ '--swatch': color })
}

export function resolveTransactionKind(row: {
  kind?: unknown
  counterpart_account_id?: unknown
  [key: string]: unknown
}): BudgetKind {
  if (row.kind === 'transfer' || parseRelationalRef(row.counterpart_account_id)) {
    return 'transfer'
  }
  if (row.kind === 'income') {
    return 'income'
  }
  return 'expense'
}

export function BudgetKindChip({ kind }: { kind: string }) {
  const { t } = useTranslation()
  const resolved: BudgetKind =
    kind === 'transfer' || kind === 'income' || kind === 'expense' ? kind : 'expense'
  return (
    <span className={`budget-chip budget-chip--${resolved}`}>
      {t(`budget.kind.${resolved}`)}
    </span>
  )
}

export function BudgetProgressBar({
  percent,
  color,
  kind,
}: {
  percent: number
  color?: string | null
  kind?: string
}) {
  const over = percent > 100
  const fillClass = [
    'budget-bar__fill',
    kind === 'income' ? 'budget-bar__fill--income' : '',
    kind === 'expense' ? 'budget-bar__fill--expense' : '',
    over ? 'budget-bar__fill--over' : '',
  ]
    .filter(Boolean)
    .join(' ')
  return (
    <div className="budget-bar">
      <div className="budget-bar__track">
        <div
          className={fillClass}
          style={{
            ...swatchStyle(color),
            width: `${clampPercent(percent)}%`,
          }}
        />
      </div>
    </div>
  )
}

export function SignedAmountField(props: FieldSnippetProps) {
  if (props.mode === 'edit') {
    return <FloatField {...props} />
  }
  if (props.value == null || props.value === '') {
    return <span className="field-empty">—</span>
  }
  const number = Number(props.value)
  if (Number.isNaN(number)) {
    return <span className="field-float">{String(props.value)}</span>
  }
  const tone = number > 0 ? 'income' : 'expense'
  return (
    <span className={`budget-amount budget-amount--${tone}`}>
      {number > 0 ? '+' : ''}
      {formatMoney(number)}
    </span>
  )
}

export function BudgetProgressField(props: FieldSnippetProps) {
  if (props.mode === 'edit') {
    return <FloatField {...props} />
  }
  if (props.value == null || props.value === '') {
    return <span className="field-empty">—</span>
  }
  const percent = Number(props.value)
  if (Number.isNaN(percent)) {
    return <span className="field-float">{String(props.value)}</span>
  }
  return (
    <div className="budget-progress-cell">
      <BudgetProgressBar percent={percent} />
      <span className="budget-progress-cell__label">{Math.round(percent)}%</span>
    </div>
  )
}

let widgetsRegistered = false

export function registerBudgetWidgets(): void {
  if (widgetsRegistered) {
    return
  }
  widgetsRegistered = true
  registerFieldWidget('budget_signed', SignedAmountField)
  registerFieldWidget('budget_progress', BudgetProgressField)
}

registerBudgetWidgets()
