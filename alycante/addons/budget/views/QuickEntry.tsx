import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { createModelRecord, dedupedFetchJson } from '@/core/api'
import { messageFromApiError } from '@/core/apiError'
import { parseRelationalRef } from '@/core/fields/parseValues'
import { appendDomainParam } from '@/core/search'
import type { AddonPageProps, ModelRecord } from '@/core/types'
import {
  BudgetKindChip,
  formatMoney,
  resolveTransactionKind,
} from './budgetUi'

export const pageDefinition = {
  id: 'budget.quick',
  name: 'Ajout rapide',
  type: 'list',
  path: '/budget/quick',
} as const

const RECENT_LIMIT = 10
const KEYPAD_KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'C', '0', ',', 'back'] as const

type TransactionKind = 'expense' | 'income'

type AccountOption = {
  id: number
  name: string
}

type EnvelopeOption = {
  id: number
  name: string
  kind: string
}

function todayIso(): string {
  const day = new Date()
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`
}

function formatShortDate(iso: unknown): string | null {
  if (typeof iso !== 'string' || !iso) {
    return null
  }
  const parsed = new Date(`${iso}T00:00:00`)
  if (Number.isNaN(parsed.getTime())) {
    return iso
  }
  return new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' }).format(parsed)
}

function normalizeAmountInput(raw: string): string {
  const next = raw.replace(/\./g, ',').replace(/[^\d,]/g, '')
  const comma = next.indexOf(',')
  if (comma === -1) {
    return next
  }
  return `${next.slice(0, comma + 1)}${next.slice(comma + 1).replace(/,/g, '').slice(0, 2)}`
}

function parseAmount(input: string): number | null {
  const trimmed = input.trim()
  if (!trimmed) {
    return null
  }
  const value = Number(trimmed.replace(',', '.'))
  if (!Number.isFinite(value) || value <= 0) {
    return null
  }
  return Math.round(value * 100) / 100
}

function applyKey(current: string, key: (typeof KEYPAD_KEYS)[number]): string {
  if (key === 'C') {
    return ''
  }
  if (key === 'back') {
    return current.slice(0, -1)
  }
  return normalizeAmountInput(`${current}${key}`)
}

function displayName(value: unknown): string {
  const ref = parseRelationalRef(value)
  return ref?.display_name ?? ''
}

function recordId(row: ModelRecord): number | null {
  const id = Number(row.id)
  return Number.isFinite(id) ? id : null
}

export default function QuickEntry({ page }: AddonPageProps) {
  const { t } = useTranslation()
  const amountRef = useRef<HTMLInputElement>(null)
  const didInitAccount = useRef(false)

  const [accounts, setAccounts] = useState<AccountOption[]>([])
  const [envelopes, setEnvelopes] = useState<EnvelopeOption[]>([])
  const [recent, setRecent] = useState<ModelRecord[]>([])
  const [loadStatus, setLoadStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [loadError, setLoadError] = useState<string | null>(null)

  const [amountInput, setAmountInput] = useState('')
  const [kind, setKind] = useState<TransactionKind>('expense')
  const [date, setDate] = useState(todayIso)
  const [accountId, setAccountId] = useState<number | ''>('')
  const [envelopeId, setEnvelopeId] = useState<number | ''>('')
  const [name, setName] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const loadLists = useCallback(async () => {
    const [accountRows, envelopeRows, txRows] = await Promise.all([
      dedupedFetchJson<ModelRecord[]>(
        appendDomainParam('/api/budget/accounts/', [['active', '=', true]]),
      ),
      dedupedFetchJson<ModelRecord[]>(
        appendDomainParam('/api/budget/envelopes/', [['active', '=', true]]),
      ),
      dedupedFetchJson<ModelRecord[]>('/api/budget/transactions/'),
    ])

    const nextAccounts = accountRows
      .map((row) => {
        const id = recordId(row)
        if (id == null || typeof row.name !== 'string') {
          return null
        }
        return { id, name: row.name }
      })
      .filter((row): row is AccountOption => row != null)

    const nextEnvelopes = envelopeRows
      .map((row) => {
        const id = recordId(row)
        if (id == null || typeof row.name !== 'string') {
          return null
        }
        return { id, name: row.name, kind: String(row.kind ?? '') }
      })
      .filter((row): row is EnvelopeOption => row != null)

    setAccounts(nextAccounts)
    setEnvelopes(nextEnvelopes)
    setRecent(txRows.slice(0, RECENT_LIMIT))

    if (!didInitAccount.current) {
      didInitAccount.current = true
      if (nextAccounts[0]) {
        setAccountId(nextAccounts[0].id)
      }
    }
  }, [])

  useEffect(() => {
    let cancelled = false

    async function load() {
      setLoadStatus('loading')
      setLoadError(null)
      try {
        await loadLists()
        if (!cancelled) {
          setLoadStatus('ready')
        }
      } catch (err) {
        if (!cancelled) {
          setLoadStatus('error')
          setLoadError(messageFromApiError(err, t))
        }
      }
    }

    void load()
    return () => {
      cancelled = true
    }
  }, [loadLists, t])

  const handleKindChange = (nextKind: TransactionKind) => {
    setKind(nextKind)
    if (envelopeId !== '') {
      const selected = envelopes.find((envelope) => envelope.id === envelopeId)
      if (selected && selected.kind !== nextKind) {
        setEnvelopeId('')
      }
    }
  }

  const handleEnvelopeChange = (value: string) => {
    if (!value) {
      setEnvelopeId('')
      return
    }
    const id = Number(value)
    setEnvelopeId(id)
    const selected = envelopes.find((envelope) => envelope.id === id)
    if (selected?.kind === 'income' || selected?.kind === 'expense') {
      setKind(selected.kind)
    }
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (submitting || accounts.length === 0) {
      return
    }

    const amount = parseAmount(amountInput)
    if (amount == null) {
      setFormError(t('budget.quick.amountRequired'))
      amountRef.current?.focus()
      return
    }
    if (accountId === '') {
      setFormError(t('validation.required', { field: t('budget.quick.account') }))
      return
    }

    const selectedEnvelope =
      envelopeId === '' ? undefined : envelopes.find((envelope) => envelope.id === envelopeId)
    const label = name.trim() || selectedEnvelope?.name || t(`budget.kind.${kind}`)

    setSubmitting(true)
    setFormError(null)
    try {
      const created = await createModelRecord('budget.transaction', {
        name: label,
        date,
        amount,
        kind,
        account_id: accountId,
        envelope_id: envelopeId === '' ? null : envelopeId,
      })
      setRecent((current) => [created, ...current].slice(0, RECENT_LIMIT))
      setAmountInput('')
      setName('')
      setEnvelopeId('')
      amountRef.current?.focus()
    } catch (err) {
      setFormError(messageFromApiError(err, t, { fallbackKey: 'errors.failedSaveRecord' }))
    } finally {
      setSubmitting(false)
    }
  }

  const handleDelete = async (id: number) => {
    const previous = recent
    setDeletingId(id)
    setFormError(null)
    setRecent((current) => current.filter((row) => recordId(row) !== id))
    try {
      await dedupedFetchJson('/api/budget/transactions/unlink/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: [id] }),
      })
    } catch (err) {
      setRecent(previous)
      setFormError(messageFromApiError(err, t, { fallbackKey: 'errors.failedDeleteRecord' }))
    } finally {
      setDeletingId(null)
    }
  }

  const formDisabled = loadStatus !== 'ready' || accounts.length === 0 || submitting
  const submitLabel = submitting
    ? t('budget.quick.submitting')
    : kind === 'income'
      ? t('budget.quick.submitIncome')
      : t('budget.quick.submitExpense')

  return (
    <section className="budget-page budget-page--quick">
      <header className="model-page__header">
        <h1>{page.name}</h1>
        <p className="model-page__subtitle">{t('budget.quick.subtitle')}</p>
      </header>

      {loadStatus === 'loading' && <p className="page-status">{t('status.loading')}</p>}
      {loadError && <p className="page-status page-status--error">{loadError}</p>}

      {loadStatus !== 'loading' && (
        <form className="budget-quick__form" onSubmit={(event) => void handleSubmit(event)}>
          {formError && (
            <p className="page-status page-status--error budget-quick__alert">{formError}</p>
          )}
          {loadStatus === 'ready' && accounts.length === 0 && (
            <p className="budget-empty budget-quick__alert">{t('budget.quick.noAccounts')}</p>
          )}

          <section className="budget-quick__pad">
            <div className="budget-quick__amount">
              <label className="budget-quick__field-label" htmlFor="budget-quick-amount">
                {t('budget.quick.amount')}
              </label>
              <input
                ref={amountRef}
                id="budget-quick-amount"
                className="field-input budget-quick__amount-input"
                type="text"
                inputMode="decimal"
                autoComplete="off"
                autoFocus
                value={amountInput}
                disabled={formDisabled}
                onChange={(event) => setAmountInput(normalizeAmountInput(event.target.value))}
              />
            </div>

            <div className="budget-quick__kind" role="group">
              <button
                type="button"
                className={`budget-quick__kind-btn${kind === 'expense' ? ' budget-quick__kind-btn--active' : ''}`}
                aria-pressed={kind === 'expense'}
                disabled={formDisabled}
                onClick={() => handleKindChange('expense')}
              >
                {t('budget.quick.expense')}
              </button>
              <button
                type="button"
                className={`budget-quick__kind-btn${kind === 'income' ? ' budget-quick__kind-btn--active' : ''}`}
                aria-pressed={kind === 'income'}
                disabled={formDisabled}
                onClick={() => handleKindChange('income')}
              >
                {t('budget.quick.income')}
              </button>
            </div>

            <div className="budget-quick__keypad" aria-hidden="true">
              {KEYPAD_KEYS.map((key) => (
                <button
                  key={key}
                  type="button"
                  tabIndex={-1}
                  className={`budget-quick__key${key === 'back' ? ' budget-quick__key--wide' : ''}`}
                  disabled={formDisabled}
                  aria-label={
                    key === 'C'
                      ? t('budget.quick.clearAmount')
                      : key === 'back'
                        ? t('budget.quick.backspace')
                        : undefined
                  }
                  onClick={() => setAmountInput((current) => applyKey(current, key))}
                >
                  {key === 'back' ? t('budget.quick.backspace') : key}
                </button>
              ))}
            </div>

            <button
              type="submit"
              className="action-bar__btn action-bar__btn--primary budget-quick__submit"
              disabled={formDisabled}
            >
              {submitLabel}
            </button>
          </section>

          <section className="budget-quick__side">
            <div className="budget-quick__fields">
              <div className="budget-quick__field">
                <label className="budget-quick__field-label" htmlFor="budget-quick-date">
                  {t('budget.quick.date')}
                </label>
                <input
                  id="budget-quick-date"
                  className="field-input"
                  type="date"
                  value={date}
                  disabled={formDisabled}
                  required
                  onChange={(event) => setDate(event.target.value)}
                />
              </div>

              <div className="budget-quick__field">
                <label className="budget-quick__field-label" htmlFor="budget-quick-account">
                  {t('budget.quick.account')}
                </label>
                <select
                  id="budget-quick-account"
                  className="field-input"
                  value={accountId === '' ? '' : String(accountId)}
                  disabled={formDisabled}
                  required
                  onChange={(event) =>
                    setAccountId(event.target.value ? Number(event.target.value) : '')
                  }
                >
                  <option value="">{t('budget.quick.selectAccount')}</option>
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="budget-quick__field">
                <label className="budget-quick__field-label" htmlFor="budget-quick-envelope">
                  {t('budget.quick.envelope')}
                </label>
                <select
                  id="budget-quick-envelope"
                  className="field-input"
                  value={envelopeId === '' ? '' : String(envelopeId)}
                  disabled={formDisabled}
                  onChange={(event) => handleEnvelopeChange(event.target.value)}
                >
                  <option value="">{t('budget.quick.noEnvelope')}</option>
                  {envelopes.map((envelope) => (
                    <option key={envelope.id} value={envelope.id}>
                      {envelope.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="budget-quick__field">
                <label className="budget-quick__field-label" htmlFor="budget-quick-label">
                  {t('budget.quick.label')}
                </label>
                <input
                  id="budget-quick-label"
                  className="field-input"
                  type="text"
                  value={name}
                  disabled={formDisabled}
                  onChange={(event) => setName(event.target.value)}
                />
              </div>
            </div>

            <div className="budget-quick__recent">
              <div className="budget-dashboard__section-heading">
                <h2 className="budget-dashboard__section-title">{t('budget.quick.recent')}</h2>
                <p className="budget-dashboard__section-meta">{t('budget.quick.recentLimit')}</p>
              </div>
              {recent.length === 0 ? (
                <p className="budget-empty">{t('budget.quick.noRecent')}</p>
              ) : (
                <ul className="budget-quick__recent-list">
                  {recent.map((row) => {
                    const id = recordId(row)
                    if (id == null) {
                      return null
                    }
                    const rowKind = resolveTransactionKind(row)
                    const amount = Number(row.amount) || 0
                    const signed = rowKind === 'income' ? amount : -amount
                    return (
                      <li key={id} className="budget-quick__recent-item">
                        <div className="budget-quick__recent-main">
                          <p className="budget-quick__recent-date">{formatShortDate(row.date)}</p>
                          <Link to={`/budget/transactions/${id}`}>
                            {typeof row.name === 'string' ? row.name : `#${id}`}
                          </Link>
                          <p className="budget-quick__recent-meta">
                            {[displayName(row.envelope_id), displayName(row.account_id)]
                              .filter(Boolean)
                              .join(' · ') || '—'}
                          </p>
                        </div>
                        <BudgetKindChip kind={rowKind} />
                        <span
                          className={`budget-quick__recent-amount budget-quick__recent-amount--${rowKind === 'income' ? 'income' : 'expense'}`}
                        >
                          {signed > 0 ? '+' : signed < 0 ? '−' : ''}
                          {formatMoney(Math.abs(amount))}
                        </span>
                        <button
                          type="button"
                          className="budget-quick__remove"
                          disabled={deletingId === id}
                          onClick={() => void handleDelete(id)}
                        >
                          {deletingId === id ? t('actions.deleting') : t('budget.quick.remove')}
                        </button>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>
          </section>
        </form>
      )}
    </section>
  )
}
