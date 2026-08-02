// @vitest-environment jsdom

import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { RelationalCreateModal } from '@/core/fields/relational/RelationalCreateModal'
import type { PageDefinition } from '@/core/types'

const navigateMock = vi.fn()
const modelFormValues = { name: 'Draft status' }

const statusCreatePage: PageDefinition = {
  page_id: 'project.status.create',
  type: 'form',
  path: '/project/status/new',
  addon: 'project',
  model: 'project.status',
  name: 'Status',
  fields: ['name'],
}

const returnContext = {
  returnTo: '/projects/3',
  pickerReturn: { fieldName: 'status_id' },
  parentFormDraft: { project_id: 1 },
}

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => key,
  }),
}))

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>()
  return {
    ...actual,
    useNavigate: () => navigateMock,
  }
})

vi.mock('@/core/ModelContext', () => ({
  ModelProvider: ({ children }: { children: React.ReactNode }) => children,
}))

vi.mock('@/core/ModelFormPage', () => ({
  ModelFormShell: ({ children }: { children: React.ReactNode }) => children,
  ModelFormFields: () => createElement('div', { 'data-testid': 'form-fields' }),
  ModelFormSaveButton: () => createElement('button', { type: 'submit' }, 'Save'),
  useModelFormContext: () => ({
    values: modelFormValues,
    error: null,
  }),
}))

async function renderCreateModal(onClose: ReturnType<typeof vi.fn> = vi.fn()) {
  navigateMock.mockClear()
  document.body.innerHTML = ''

  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(RelationalCreateModal, {
          page: statusCreatePage,
          title: 'Status',
          createPath: '/project/status/new',
          returnContext,
          onClose,
          onCreated: vi.fn(),
        }),
      ),
    )
  })

  return {
    container,
    onClose,
    unmount: () => {
      root.unmount()
      document.body.innerHTML = ''
    },
  }
}

describe('RelationalCreateModal', () => {
  it('navigates to full-page create with draft and return context when extend is clicked', async () => {
    const onClose = vi.fn()
    const { unmount } = await renderCreateModal(onClose)

    const extendButton = document.body.querySelector('.modal__extend') as HTMLButtonElement
    expect(extendButton).toBeTruthy()

    await act(async () => {
      extendButton.click()
    })

    expect(onClose).toHaveBeenCalledTimes(1)
    expect(navigateMock).toHaveBeenCalledWith('/project/status/new', {
      state: {
        ...returnContext,
        initialValues: modelFormValues,
      },
    })

    unmount()
  })

  it('renders extend button to the left of the close button', async () => {
    const { unmount } = await renderCreateModal()

    const actions = document.body.querySelector('.modal__header-actions')
    const buttons = actions?.querySelectorAll('button')
    expect(buttons?.[0]?.classList.contains('modal__extend')).toBe(true)
    expect(buttons?.[1]?.classList.contains('modal__close')).toBe(true)

    unmount()
  })
})
