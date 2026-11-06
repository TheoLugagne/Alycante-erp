import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { dedupedFetchJson } from '@/core/api'
import { messageFromApiError } from '@/core/apiError'
import type { AddonPageProps } from '@/core/types'
import {
  BudgetKindChip,
  BudgetProgressBar,
  clampPercent,
  cssVars,
  formatMoney,
  swatchStyle,
} from './budgetUi'

export const pageDefinition = {
  id: 'budget.dashboard',
  name: 'Tableau de bord',
  type: 'list',
  path: '/budget',
} as const

const DATE = new Intl.DateTimeFormat('fr-FR', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
})

type AccountRow = {
  id: number
  name: string
  account_type: string
  bank_name: string | null
  color: string | null
  balance: number
  savings_goal: number
  savings_progress: number
}

type EnvelopeRow = {
  id: number
  name: string
  kind: string
  periodicity: string
  color: string | null
  amount_planned: number
  current_actual: number
  current_remaining: number
  current_percent: number
}

type UpcomingRow = {
  id: number
  name: string
  kind: string
  amount: number
  account_id: number | null
  envelope_id: number | null
  frequency: string
  next_due_date: string | null
  auto_generate: boolean
}

type DashboardTotals = {
  balance: number
  savings: number
  savings_goal: number
  income_planned: number
  income_actual: number
  expense_planned: number
  expense_actual: number
  remaining: number
}

type DashboardPayload = {
  accounts: AccountRow[]
  savings: AccountRow[]
  envelopes: EnvelopeRow[]
  upcoming: UpcomingRow[]
  totals: DashboardTotals
}

type GenerateResult = {
  created: number
  periods: number
}

function formatDate(iso: string | null): string {
  if (!iso) {
    return '—'
  }
  const parsed = new Date(`${iso}T00:00:00`)
  if (Number.isNaN(parsed.getTime())) {
    return iso
  }
  return DATE.format(parsed)
}

function todayIso(): string {
  const day = new Date()
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`
}

function relNameById(rows: { id: number; name: string }[], id: number | null): string | null {
  if (id == null) {
    return null
  }
  return rows.find((row) => row.id === id)?.name ?? null
}

function translateKnown(t: (key: string) => string, prefix: string, value: string): string {
  const key = `${prefix}.${value}`
  const translated = t(key)
  return translated === key ? value : translated
}

function envelopeStatus(envelope: EnvelopeRow): 'over' | 'reached' | 'remaining' {
  if (envelope.current_percent > 100) {
    return 'over'
  }
  if (
    envelope.amount_planned > 0 &&
    (envelope.current_percent >= 100 || envelope.current_remaining <= 0)
  ) {
    return 'reached'
  }
  return 'remaining'
}

function flowPercent(actual: number, planned: number): number {
  if (!(planned > 0)) {
    return 0
  }
  return (100 * actual) / planned
}

export default function BudgetDashboard({ page }: AddonPageProps) {
  const { t, i18n } = useTranslation()
  const [data, setData] = useState<DashboardPayload | null>(null)
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [error, setError] = useState<string | null>(null)
  const [generating, setGenerating] = useState(false)
  const [generateInfo, setGenerateInfo] = useState<string | null>(null)

  const loadDashboard = useCallback(
    async (options?: { silent?: boolean }) => {
      if (!options?.silent) {
        setStatus('loading')
        setError(null)
      }
      try {
        const payload = await dedupedFetchJson<DashboardPayload>('/api/budget/dashboard/')
        setData(payload)
        setStatus('ready')
        setError(null)
      } catch (err) {
        if (!options?.silent) {
          setData(null)
          setStatus('error')
        }
        setError(messageFromApiError(err, t))
      }
    },
    [t],
  )

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        const payload = await dedupedFetchJson<DashboardPayload>('/api/budget/dashboard/')
        if (!cancelled) {
          setData(payload)
          setStatus('ready')
          setError(null)
        }
      } catch (err) {
        if (!cancelled) {
          setData(null)
          setStatus('error')
          setError(messageFromApiError(err, t))
        }
      }
    }

    void load()
    return () => {
      cancelled = true
    }
  }, [t])

  const handleGenerate = async () => {
    setGenerating(true)
    setGenerateInfo(null)
    try {
      const result = await dedupedFetchJson<GenerateResult>('/api/budget/generate/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      })
      setGenerateInfo(
        t('budget.dashboard.generated', {
          created: result.created,
          periods: result.periods,
        }),
      )
      await loadDashboard({ silent: true })
    } catch (err) {
      setError(messageFromApiError(err, t, { fallbackKey: 'status.actionFailed' }))
    } finally {
      setGenerating(false)
    }
  }

  const today = todayIso()
  const monthLabel = new Intl.DateTimeFormat(i18n.language || 'fr-FR', {
    month: 'long',
    year: 'numeric',
  }).format(new Date())
  const savingsPercent =
    data && data.totals.savings_goal > 0
      ? (100 * data.totals.savings) / data.totals.savings_goal
      : 0
  const accountNamesSummary = data?.accounts.map((account) => account.name).join(' · ') ?? ''

  return (
    <section className="budget-page budget-page--dashboard">
      <header className="model-page__header model-page__header--with-actions">
        <div className="model-page__header-main">
          <h1>{page.name}</h1>
          <p className="model-page__subtitle">{monthLabel}</p>
        </div>
        <button
          type="button"
          className="action-bar__btn action-bar__btn--primary"
          disabled={generating || status !== 'ready'}
          aria-busy={generating}
          onClick={() => void handleGenerate()}
        >
          {generating ? t('budget.dashboard.generating') : t('budget.dashboard.generate')}
        </button>
      </header>

      {status === 'loading' && (
        <div className="budget-skeleton" aria-busy="true">
          <div className="budget-skeleton__hero">
            <div className="budget-skeleton__block" />
            <div className="budget-skeleton__block" />
            <div className="budget-skeleton__block" />
          </div>
          <div className="budget-skeleton__block budget-skeleton__block--wide" />
        </div>
      )}

      {status === 'error' && error && (
        <div className="budget-banner budget-banner--error">
          <p className="page-status page-status--error">{error}</p>
          <button type="button" className="action-bar__btn" onClick={() => void loadDashboard()}>
            {t('budget.dashboard.retry')}
          </button>
        </div>
      )}
      {status !== 'error' && error && <p className="page-status page-status--error">{error}</p>}
      {generateInfo && <p className="page-status">{generateInfo}</p>}

      {status === 'ready' && data && (
        <>
          <div className="budget-dashboard__hero">
            <article className="budget-hero budget-hero--remaining">
              <p className="budget-hero__label">{t('budget.dashboard.leftToSpend')}</p>
              <p className="budget-hero__value">{formatMoney(data.totals.remaining)}</p>
              <p className="budget-hero__meta">
                {t('budget.dashboard.onPlanned', {
                  planned: formatMoney(data.totals.expense_planned),
                })}
              </p>
            </article>
            <article className="budget-hero budget-hero--balance">
              <p className="budget-hero__label">{t('budget.dashboard.accountsBalance')}</p>
              <p className="budget-hero__value">{formatMoney(data.totals.balance)}</p>
              {accountNamesSummary ? (
                <p className="budget-hero__meta">{accountNamesSummary}</p>
              ) : null}
            </article>
            <article className="budget-hero budget-hero--flow">
              <p className="budget-hero__label">{t('budget.dashboard.monthFlow')}</p>
              <div className="budget-flow__row">
                <div className="budget-flow__meta">
                  <BudgetKindChip kind="income" />
                  <span>
                    {formatMoney(data.totals.income_actual)}
                    {' / '}
                    {formatMoney(data.totals.income_planned)}
                  </span>
                </div>
                <BudgetProgressBar
                  percent={flowPercent(data.totals.income_actual, data.totals.income_planned)}
                  kind="income"
                />
              </div>
              <div className="budget-flow__row">
                <div className="budget-flow__meta">
                  <BudgetKindChip kind="expense" />
                  <span>
                    {formatMoney(data.totals.expense_actual)}
                    {' / '}
                    {formatMoney(data.totals.expense_planned)}
                  </span>
                </div>
                <BudgetProgressBar
                  percent={flowPercent(data.totals.expense_actual, data.totals.expense_planned)}
                  kind="expense"
                />
              </div>
            </article>
          </div>

          <div className="budget-dashboard__main">
            <section className="budget-dashboard__section budget-dashboard__envelopes">
              <div className="budget-dashboard__section-heading">
                <h2 className="budget-dashboard__section-title">
                  {t('budget.dashboard.envelopes')}
                  {monthLabel ? ` · ${monthLabel}` : ''}
                </h2>
                {data.envelopes.length > 0 ? (
                  <p className="budget-dashboard__section-meta">
                    {t('budget.dashboard.activeCount', { count: data.envelopes.length })}
                  </p>
                ) : null}
              </div>
              {data.envelopes.length === 0 ? (
                <p className="budget-empty">{t('budget.dashboard.noEnvelopes')}</p>
              ) : (
                <ul className="budget-envelope-list">
                  {data.envelopes.map((envelope) => {
                    const state = envelopeStatus(envelope)
                    return (
                      <li
                        key={envelope.id}
                        className={`budget-envelope${state === 'over' ? ' budget-envelope--over' : ''}`}
                      >
                        <div className="budget-envelope__head">
                          <span
                            className="budget-account-card__swatch"
                            style={swatchStyle(envelope.color)}
                          />
                          <Link to={`/budget/envelopes/${envelope.id}`}>{envelope.name}</Link>
                          <BudgetKindChip kind={envelope.kind} />
                        </div>
                        <BudgetProgressBar
                          percent={envelope.current_percent}
                          color={envelope.color}
                          kind={envelope.kind}
                        />
                        <div className="budget-bar__meta">
                          <span>
                            {formatMoney(envelope.current_actual)} /{' '}
                            {formatMoney(envelope.amount_planned)}
                          </span>
                          <span
                            className={
                              state === 'over'
                                ? 'budget-envelope__status budget-envelope__status--over'
                                : 'budget-envelope__status'
                            }
                          >
                            {state === 'over'
                              ? `${Math.round(envelope.current_percent)}% · ${t('budget.dashboard.over')}`
                              : state === 'reached'
                                ? `${Math.round(envelope.current_percent)}% · ${t('budget.dashboard.reached')}`
                                : `${formatMoney(envelope.current_remaining)} ${t('budget.dashboard.remaining')}`}
                          </span>
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </section>

            <aside className="budget-dashboard__aside">
              <section className="budget-dashboard__section">
                <h2 className="budget-dashboard__section-title">{t('budget.dashboard.accounts')}</h2>
                {data.accounts.length === 0 ? (
                  <p className="budget-empty">{t('budget.dashboard.noAccounts')}</p>
                ) : (
                  <ul className="budget-account-list">
                    {data.accounts.map((account) => (
                      <li key={account.id} className="budget-account-card">
                        <span
                          className="budget-account-card__swatch"
                          style={swatchStyle(account.color)}
                        />
                        <div className="budget-account-card__body">
                          <Link
                            className="budget-account-card__name"
                            to={`/budget/accounts/${account.id}`}
                          >
                            {account.name}
                          </Link>
                          <p className="budget-account-card__meta">
                            {[
                              translateKnown(t, 'budget.accountType', account.account_type),
                              account.bank_name,
                            ]
                              .filter(Boolean)
                              .join(' · ')}
                          </p>
                        </div>
                        <p className="budget-account-card__balance">
                          {formatMoney(account.balance)}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="budget-dashboard__section">
                <h2 className="budget-dashboard__section-title">{t('budget.dashboard.savings')}</h2>
                {data.savings.length === 0 ? (
                  <p className="budget-empty">{t('budget.dashboard.noSavings')}</p>
                ) : (
                  <div className="budget-savings">
                    <div
                      className={`budget-gauge${savingsPercent > 100 ? ' budget-gauge--over' : ''}`}
                      style={cssVars({
                        '--p': clampPercent(savingsPercent),
                        ...(data.savings[0]?.color ? { '--swatch': data.savings[0].color } : {}),
                      })}
                    >
                      <div className="budget-gauge__hole">
                        <span className="budget-gauge__label">
                          {Math.round(clampPercent(savingsPercent))}%
                        </span>
                      </div>
                    </div>
                    <p className="budget-savings__summary">
                      {formatMoney(data.totals.savings)}
                      {data.totals.savings_goal > 0
                        ? ` / ${formatMoney(data.totals.savings_goal)}`
                        : ''}
                    </p>
                    <ul className="budget-savings__list">
                      {data.savings.map((account) => (
                        <li key={account.id} className="budget-savings__item">
                          <div className="budget-bar__meta">
                            <Link to={`/budget/accounts/${account.id}`}>{account.name}</Link>
                            <span>
                              {formatMoney(account.balance)}
                              {account.savings_goal > 0
                                ? ` · ${t('budget.dashboard.goal')} ${formatMoney(account.savings_goal)}`
                                : ''}
                            </span>
                          </div>
                          <BudgetProgressBar
                            percent={account.savings_progress}
                            color={account.color}
                          />
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>
            </aside>
          </div>

          <section className="budget-dashboard__section budget-dashboard__upcoming">
            <div className="budget-dashboard__section-heading">
              <h2 className="budget-dashboard__section-title">{t('budget.dashboard.upcoming')}</h2>
              {data.upcoming.length > 0 ? (
                <p className="budget-dashboard__section-meta">
                  {t('budget.dashboard.upcomingCount', { count: data.upcoming.length })}
                </p>
              ) : null}
            </div>
            {data.upcoming.length === 0 ? (
              <p className="budget-empty">{t('budget.dashboard.noUpcoming')}</p>
            ) : (
              <ul className="budget-upcoming">
                {data.upcoming.map((row) => {
                  const overdue = Boolean(row.next_due_date && row.next_due_date < today)
                  const accountName = relNameById(data.accounts, row.account_id)
                  const envelopeName = relNameById(data.envelopes, row.envelope_id)
                  return (
                    <li
                      key={row.id}
                      className={`budget-upcoming__row${overdue ? ' budget-upcoming__row--overdue' : ''}`}
                    >
                      <div className="budget-upcoming__when">
                        <span className="budget-upcoming__date">{formatDate(row.next_due_date)}</span>
                        {overdue ? (
                          <span className="budget-chip budget-chip--overdue">
                            {t('budget.dashboard.overdue')}
                          </span>
                        ) : null}
                      </div>
                      <div className="budget-upcoming__body">
                        <Link
                          className="budget-upcoming__name"
                          to={`/budget/recurring-payments/${row.id}`}
                        >
                          {row.name}
                        </Link>
                        <p className="budget-upcoming__meta">
                          {[accountName, envelopeName].filter(Boolean).join(' · ') || '—'}
                        </p>
                      </div>
                      <div className="budget-upcoming__aside">
                        <span
                          className={`budget-chip ${row.auto_generate ? 'budget-chip--auto' : 'budget-chip--manual'}`}
                        >
                          {row.auto_generate
                            ? t('budget.dashboard.auto')
                            : t('budget.dashboard.manual')}
                        </span>
                        <span className="budget-upcoming__amount">{formatMoney(row.amount)}</span>
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}
          </section>
        </>
      )}
    </section>
  )
}
