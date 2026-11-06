// @vitest-environment jsdom

import { act, createElement, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { PageDefinition } from '@/core/types'
import { appendDomainParam } from '@/core/search'
import BudgetDashboard, {
  pageDefinition as dashboardDefinition,
} from '@addons/budget/BudgetDashboard'
import QuickEntry, { pageDefinition as quickDefinition } from '@addons/budget/QuickEntry'

const dedupedFetchJsonMock = vi.fn()
const createModelRecordMock = vi.fn()

vi.mock('@/core/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/api')>()
  return {
    ...actual,
    dedupedFetchJson: (...args: unknown[]) => dedupedFetchJsonMock(...args),
    createModelRecord: (...args: unknown[]) => createModelRecordMock(...args),
  }
})

const dashboardPage: PageDefinition = {
  page_id: 'budget.dashboard',
  type: 'list',
  path: '/budget',
  addon: 'budget',
  name: 'Tableau de bord',
}

const quickPage: PageDefinition = {
  page_id: 'budget.quick',
  type: 'list',
  path: '/budget/quick',
  addon: 'budget',
  name: 'Ajout rapide',
}

const dashboardPayload = {
  accounts: [
    {
      id: 1,
      name: 'Courant',
      account_type: 'checking',
      bank_name: 'Banque',
      color: '#2563eb',
      balance: 1234.56,
      savings_goal: 0,
      savings_progress: 0,
    },
    {
      id: 2,
      name: 'Livret',
      account_type: 'savings',
      bank_name: null,
      color: '#166534',
      balance: 400,
      savings_goal: 1000,
      savings_progress: 40,
    },
  ],
  savings: [
    {
      id: 2,
      name: 'Livret',
      account_type: 'savings',
      bank_name: null,
      color: '#166534',
      balance: 400,
      savings_goal: 1000,
      savings_progress: 40,
    },
  ],
  envelopes: [
    {
      id: 10,
      name: 'Courses',
      kind: 'expense',
      periodicity: 'monthly',
      color: '#b91c1c',
      amount_planned: 300,
      current_actual: 120,
      current_remaining: 180,
      current_percent: 40,
    },
  ],
  upcoming: [
    {
      id: 7,
      name: 'Loyer',
      kind: 'expense',
      amount: 800,
      account_id: 1,
      envelope_id: 10,
      frequency: 'monthly',
      next_due_date: '2099-12-01',
      auto_generate: true,
    },
  ],
  totals: {
    balance: 1634.56,
    savings: 400,
    savings_goal: 1000,
    income_planned: 0,
    income_actual: 0,
    expense_planned: 300,
    expense_actual: 120,
    remaining: 180,
  },
}

const accounts = [{ id: 1, name: 'Courant', active: true }]
const envelopes = [
  { id: 10, name: 'Courses', kind: 'expense', active: true },
  { id: 11, name: 'Salaire', kind: 'income', active: true },
]

function transactionRow(id: number, name = `Tx ${id}`) {
  return {
    id,
    name,
    date: '2026-11-01',
    kind: 'expense',
    amount: 12,
    account_id: { id: 1, display_name: 'Courant' },
    envelope_id: { id: 10, display_name: 'Courses' },
    signed_amount: -12,
  }
}

function emptyDashboard() {
  return {
    accounts: [],
    savings: [],
    envelopes: [],
    upcoming: [],
    totals: {
      balance: 0,
      savings: 0,
      savings_goal: 0,
      income_planned: 0,
      income_actual: 0,
      expense_planned: 0,
      expense_actual: 0,
      remaining: 0,
    },
  }
}

async function renderInRouter(node: ReactNode) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  await act(async () => {
    root.render(createElement(MemoryRouter, null, node))
  })
  await act(async () => {
    await Promise.resolve()
    await Promise.resolve()
  })

  return {
    container,
    async unmount() {
      await act(async () => {
        root.unmount()
      })
      container.remove()
    },
  }
}

function setNativeValue(element: HTMLInputElement | HTMLSelectElement, value: string) {
  const proto =
    element instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype
  Object.getOwnPropertyDescriptor(proto, 'value')?.set?.call(element, value)
  element.dispatchEvent(
    new Event(element instanceof HTMLSelectElement ? 'change' : 'input', { bubbles: true }),
  )
}

function mockBudgetApi(options?: {
  dashboard?: unknown
  dashboardError?: Error
  transactions?: unknown[]
  created?: Record<string, unknown>
}) {
  const transactions = options?.transactions ?? [transactionRow(21), transactionRow(20)]
  const created = options?.created ?? {
    id: 99,
    name: 'Courses',
    date: '2026-11-06',
    kind: 'expense',
    amount: 12.5,
    account_id: { id: 1, display_name: 'Courant' },
    envelope_id: null,
  }
  createModelRecordMock.mockResolvedValue(created)
  dedupedFetchJsonMock.mockImplementation(async (url: string) => {
    if (url === '/api/budget/dashboard/') {
      if (options?.dashboardError) {
        throw options.dashboardError
      }
      return options?.dashboard ?? dashboardPayload
    }
    if (url === '/api/budget/generate/') {
      return { created: 2, periods: 1 }
    }
    if (url.startsWith('/api/budget/accounts/')) {
      return accounts
    }
    if (url.startsWith('/api/budget/envelopes/')) {
      return envelopes
    }
    if (url === '/api/budget/transactions/unlink/') {
      return undefined
    }
    if (url.startsWith('/api/budget/transactions/')) {
      return transactions
    }
    throw new Error(`Unexpected URL ${url}`)
  })
}

describe('budget custom pages', () => {
  beforeEach(() => {
    dedupedFetchJsonMock.mockReset()
    createModelRecordMock.mockReset()
    document.body.replaceChildren()
  })

  it('keeps dashboard and quick-entry pageDefinition as custom list pages', () => {
    expect(dashboardDefinition.type).toBe('list')
    expect('model' in dashboardDefinition).toBe(false)
    expect(dashboardDefinition.name).toBe('Tableau de bord')
    expect(quickDefinition.type).toBe('list')
    expect('model' in quickDefinition).toBe(false)
    expect(quickDefinition.name).toBe('Ajout rapide')
  })

  it('loads dashboard accounts, savings, envelopes and upcoming names', async () => {
    mockBudgetApi()
    const { container, unmount } = await renderInRouter(
      createElement(BudgetDashboard, { page: dashboardPage }),
    )

    expect(dedupedFetchJsonMock).toHaveBeenCalledWith('/api/budget/dashboard/')
    expect(container.textContent).toContain('Courant')
    expect(container.textContent).toContain('Livret')
    expect(container.textContent).toContain('Courses')
    expect(container.textContent).toContain('Loyer')
    expect(container.textContent).toContain('Courant')
    expect(container.textContent).toMatch(/€/)
    expect(container.querySelector('.budget-gauge')).not.toBeNull()
    expect(container.querySelector('.budget-bar__fill')).not.toBeNull()
    expect(container.textContent).toContain('Upcoming due dates')
    expect(container.textContent).toContain('Left to spend')
    expect(container.textContent).toMatch(/November 2026|novembre 2026/i)
    expect(container.textContent).toContain('180,00')
    expect(container.textContent).toContain('300,00')
    expect(container.querySelector('a[href$="/new"]')).toBeNull()

    await unmount()
  })

  it('shows empty states when dashboard collections are empty', async () => {
    mockBudgetApi({ dashboard: emptyDashboard() })
    const { container, unmount } = await renderInRouter(
      createElement(BudgetDashboard, { page: dashboardPage }),
    )

    expect(container.textContent).toContain('No accounts yet.')
    expect(container.textContent).toContain('No savings accounts.')
    expect(container.textContent).toContain('No envelopes for the current period.')
    expect(container.textContent).toContain('No upcoming due dates.')
    expect(container.querySelector('.budget-dashboard__upcoming')).not.toBeNull()
    expect(container.querySelector('a[href$="/new"]')).toBeNull()

    await unmount()
  })

  it('posts generate then reloads the dashboard', async () => {
    mockBudgetApi()
    const { container, unmount } = await renderInRouter(
      createElement(BudgetDashboard, { page: dashboardPage }),
    )

    const button = Array.from(container.querySelectorAll('button')).find((el) =>
      el.textContent?.includes('Generate due dates'),
    )
    expect(button).toBeTruthy()

    await act(async () => {
      button?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    const generateCall = dedupedFetchJsonMock.mock.calls.find(
      ([url]) => url === '/api/budget/generate/',
    )
    expect(generateCall?.[1]).toEqual(
      expect.objectContaining({ method: 'POST', body: '{}' }),
    )
    expect(
      dedupedFetchJsonMock.mock.calls.filter(([url]) => url === '/api/budget/dashboard/'),
    ).toHaveLength(2)
    expect(container.textContent).toContain('2 transaction(s), 1 period(s) created.')

    await unmount()
  })

  it('shows an error when the dashboard request fails', async () => {
    mockBudgetApi({ dashboardError: new Error('boom') })
    const { container, unmount } = await renderInRouter(
      createElement(BudgetDashboard, { page: dashboardPage }),
    )

    expect(container.querySelector('.page-status--error')?.textContent).toContain('boom')
    expect(
      Array.from(container.querySelectorAll('button')).some((el) => el.textContent === 'Try again'),
    ).toBe(true)

    await unmount()
  })

  it('loads quick-entry options and slices recent rows to 10', async () => {
    const rows = Array.from({ length: 12 }, (_, index) => transactionRow(12 - index))
    mockBudgetApi({ transactions: rows })
    const { container, unmount } = await renderInRouter(
      createElement(QuickEntry, { page: quickPage }),
    )

    const accountUrl = appendDomainParam('/api/budget/accounts/', [['active', '=', true]])
    const envelopeUrl = appendDomainParam('/api/budget/envelopes/', [['active', '=', true]])
    const urls = dedupedFetchJsonMock.mock.calls.map(([url]) => url)
    expect(urls).toContain(accountUrl)
    expect(urls).toContain(envelopeUrl)
    expect(urls).toContain('/api/budget/transactions/')
    expect(accountUrl).toContain('true')
    expect(accountUrl).not.toContain('?active=')

    expect(container.querySelectorAll('.budget-quick__recent-item')).toHaveLength(10)
    expect(container.textContent).toContain('Tx 12')
    expect(container.textContent).not.toContain('Tx 2')
    expect(container.querySelector('select.field-input')).not.toBeNull()
    expect(container.querySelector('.budget-quick__keypad')).not.toBeNull()
    expect(container.querySelector('.field-relational-picker')).toBeNull()
    expect(
      Array.from(container.querySelectorAll('.budget-quick__key')).every(
        (el) => (el as HTMLButtonElement).tabIndex === -1,
      ),
    ).toBe(true)

    await unmount()
  })

  it('creates a transaction with integer ids and keeps account plus date', async () => {
    mockBudgetApi()
    const { container, unmount } = await renderInRouter(
      createElement(QuickEntry, { page: quickPage }),
    )

    const amount = container.querySelector('#budget-quick-amount') as HTMLInputElement
    const account = container.querySelector('#budget-quick-account') as HTMLSelectElement
    const date = container.querySelector('#budget-quick-date') as HTMLInputElement
    const keptDate = date.value
    expect(account.value).toBe('1')

    const keyFor = (label: string) =>
      Array.from(container.querySelectorAll('.budget-quick__key')).find(
        (el) => el.textContent === label,
      ) as HTMLButtonElement

    await act(async () => {
      for (const label of ['1', '2', ',', '5', '0']) {
        keyFor(label).click()
      }
    })
    expect(amount.value).toBe('12,50')

    await act(async () => {
      ;(container.querySelector('button[type="submit"]') as HTMLButtonElement).click()
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(createModelRecordMock).toHaveBeenCalledWith('budget.transaction', {
      name: 'Expense',
      date: keptDate,
      amount: 12.5,
      kind: 'expense',
      account_id: 1,
      envelope_id: null,
    })
    expect(typeof (createModelRecordMock.mock.calls[0][1] as { account_id: unknown }).account_id).toBe(
      'number',
    )
    expect(amount.value).toBe('')
    expect(account.value).toBe('1')
    expect(date.value).toBe(keptDate)

    await unmount()
  })

  it('aligns kind on envelope change without calling onchange', async () => {
    mockBudgetApi()
    const { container, unmount } = await renderInRouter(
      createElement(QuickEntry, { page: quickPage }),
    )

    const envelope = container.querySelector('#budget-quick-envelope') as HTMLSelectElement
    await act(async () => {
      setNativeValue(envelope, '11')
    })

    const income = Array.from(container.querySelectorAll('button')).find(
      (el) => el.textContent === 'Income',
    )
    expect(income?.getAttribute('aria-pressed')).toBe('true')
    expect(
      dedupedFetchJsonMock.mock.calls.some(([url]) => String(url).includes('/onchange/')),
    ).toBe(false)

    await unmount()
  })

  it('unlinks a recent row immediately', async () => {
    mockBudgetApi({ transactions: [transactionRow(21, 'Pain')] })
    const { container, unmount } = await renderInRouter(
      createElement(QuickEntry, { page: quickPage }),
    )

    expect(container.textContent).toContain('Pain')
    const deleteButton = Array.from(container.querySelectorAll('button')).find(
      (el) => el.textContent === 'Remove',
    )
    await act(async () => {
      deleteButton?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    const unlinkCall = dedupedFetchJsonMock.mock.calls.find(
      ([url]) => url === '/api/budget/transactions/unlink/',
    )
    expect(unlinkCall?.[1]).toEqual(
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ ids: [21] }),
      }),
    )
    expect(container.textContent).not.toContain('Pain')

    await unmount()
  })

  it('marks over-budget envelopes and overdue upcoming rows', async () => {
    mockBudgetApi({
      dashboard: {
        ...dashboardPayload,
        envelopes: [
          ...dashboardPayload.envelopes,
          {
            id: 12,
            name: 'Sorties',
            kind: 'expense',
            periodicity: 'monthly',
            color: '#ca8a04',
            amount_planned: 150,
            current_actual: 185,
            current_remaining: -35,
            current_percent: 123,
          },
        ],
        upcoming: [
          {
            id: 8,
            name: 'Loyer',
            kind: 'expense',
            amount: 800,
            account_id: 1,
            envelope_id: 10,
            frequency: 'monthly',
            next_due_date: '2020-01-01',
            auto_generate: true,
          },
          dashboardPayload.upcoming[0],
        ],
      },
    })
    const { container, unmount } = await renderInRouter(
      createElement(BudgetDashboard, { page: dashboardPage }),
    )

    expect(container.textContent).toContain('Sorties')
    expect(container.textContent).toContain('Over budget')
    expect(container.textContent).not.toContain('Cadeaux')
    expect(container.querySelector('.budget-envelope--over')).not.toBeNull()
    expect(container.querySelector('.budget-upcoming__row--overdue')).not.toBeNull()
    expect(container.textContent).toContain('Overdue')

    await unmount()
  })

  it('retries a failed dashboard load', async () => {
    let dashboardCalls = 0
    createModelRecordMock.mockResolvedValue({})
    dedupedFetchJsonMock.mockImplementation(async (url: string) => {
      if (url === '/api/budget/dashboard/') {
        dashboardCalls += 1
        if (dashboardCalls === 1) {
          throw new Error('boom')
        }
        return dashboardPayload
      }
      throw new Error(`Unexpected URL ${url}`)
    })
    const { container, unmount } = await renderInRouter(
      createElement(BudgetDashboard, { page: dashboardPage }),
    )

    const retry = Array.from(container.querySelectorAll('button')).find(
      (el) => el.textContent === 'Try again',
    )
    expect(retry).toBeTruthy()

    await act(async () => {
      retry?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(container.textContent).toContain('Courant')
    expect(dashboardCalls).toBe(2)

    await unmount()
  })

  it('shows a transfer chip on recent rows with a counterpart', async () => {
    mockBudgetApi({
      transactions: [
        {
          ...transactionRow(21, 'Virement Livret A'),
          kind: 'expense',
          counterpart_account_id: { id: 2, display_name: 'Livret' },
        },
      ],
    })
    const { container, unmount } = await renderInRouter(
      createElement(QuickEntry, { page: quickPage }),
    )

    expect(container.textContent).toContain('Transfer')
    expect(container.querySelector('.budget-chip--transfer')).not.toBeNull()

    await unmount()
  })

  it('disables submit when there are no accounts', async () => {
    mockBudgetApi()
    dedupedFetchJsonMock.mockImplementation(async (url: string) => {
      if (url === '/api/budget/dashboard/') {
        return dashboardPayload
      }
      if (url.startsWith('/api/budget/accounts/')) {
        return []
      }
      if (url.startsWith('/api/budget/envelopes/')) {
        return envelopes
      }
      if (url.startsWith('/api/budget/transactions/')) {
        return []
      }
      throw new Error(`Unexpected URL ${url}`)
    })
    const { container, unmount } = await renderInRouter(
      createElement(QuickEntry, { page: quickPage }),
    )

    expect(container.textContent).toContain('administrator')
    expect(
      (container.querySelector('button[type="submit"]') as HTMLButtonElement).disabled,
    ).toBe(true)

    await unmount()
  })
})
