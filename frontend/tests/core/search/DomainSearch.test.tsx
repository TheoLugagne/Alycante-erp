// @vitest-environment jsdom

import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DomainSearch } from '@/core/search/DomainSearch'
import type { SearchProps } from '@/core/search/Search'
import type { FieldMeta } from '@/core/fields/types'
import type { PageDefinition } from '@/core/types'

const searchCalls: SearchProps[] = []
const setFieldValueMock = vi.fn()

const statusField: FieldMeta = {
  name: 'status_id',
  type: 'many2one',
  string: 'Status',
  required: false,
  readonly: false,
  store: true,
  related_model: 'project.status',
  selection: null,
}

const taskListPage: PageDefinition = {
  page_id: 'project.task.list',
  type: 'list',
  path: '/project/tasks',
  addon: 'project',
  model: 'project.task',
  name: 'Tasks',
  search: { status_id: '=' },
}

vi.mock('@/core/ModelFormPage', () => ({
  useOptionalModelFormContext: () => ({
    page: { model: 'project.project' },
    values: { id: 3, name: 'Project' },
    getDraftValues: () => ({ id: 3, name: 'Project' }),
    setFieldValue: (...args: unknown[]) => setFieldValueMock(...args),
  }),
}))

vi.mock('@/core/fields/useModelFields', () => ({
  useModelFields: () => ({
    fields: [statusField],
    fieldsByName: new Map([[statusField.name, statusField]]),
    formTriggers: { onchange: [], compute: [] },
    loading: false,
    error: null,
  }),
}))

vi.mock('@/core/search/Search', () => ({
  Search: (props: SearchProps) => {
    searchCalls.push(props)
    return createElement('div', { 'data-testid': 'search-modal' })
  },
}))

describe('DomainSearch relational filters', () => {
  beforeEach(() => {
    searchCalls.length = 0
    setFieldValueMock.mockReset()
  })

  it('applies a status chosen inside a project form to the task filter', async () => {
    const onChange = vi.fn()
    const container = document.createElement('div')
    document.body.appendChild(container)
    const root = createRoot(container)

    await act(async () => {
      root.render(
        createElement(
          MemoryRouter,
          null,
          createElement(DomainSearch, {
            page: taskListPage,
            domain: [],
            onChange,
            pinnedFilters: true,
          }),
        ),
      )
    })

    const trigger = container.querySelector('.field-relational-picker__trigger') as HTMLButtonElement
    await act(async () => {
      trigger.click()
    })

    await act(async () => {
      searchCalls.at(-1)?.onSelect([{ id: 9, display_name: 'Done' }])
    })

    expect(container.querySelector('.field-relational-picker__trigger')?.textContent).toContain('Done')
    expect(setFieldValueMock).not.toHaveBeenCalled()

    const apply = [...container.querySelectorAll('button')].find((button) => button.textContent === 'Apply')
    await act(async () => {
      apply?.click()
    })

    expect(onChange).toHaveBeenCalledWith([['status_id', '=', 9]])

    root.unmount()
    container.remove()
  })
})
