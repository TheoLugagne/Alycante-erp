// @vitest-environment jsdom

import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { RelationalPicker } from '@/core/fields/relational/RelationalPicker'
import type { SearchProps } from '@/core/search/Search'

const searchCalls: SearchProps[] = []

vi.mock('@/core/ModelFormPage', () => ({
  useOptionalModelFormContext: () => null,
}))

vi.mock('@/core/PagePathsContext', () => ({
  useCreatePathForModel: (model: string | null | undefined) =>
    model === 'project.status' ? '/project/status/new' : undefined,
}))

vi.mock('@/core/search/Search', () => ({
  Search: (props: SearchProps) => {
    searchCalls.push(props)
    return createElement('div', { 'data-testid': 'search-modal' })
  },
}))

async function openPicker(props: {
  relatedModel: string
  noCreate?: boolean
}) {
  searchCalls.length = 0
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(RelationalPicker, {
          relatedModel: props.relatedModel,
          value: null,
          onChange: vi.fn(),
          noCreate: props.noCreate,
        }),
      ),
    )
  })

  const trigger = container.querySelector('.field-relational-picker__trigger') as HTMLButtonElement
  await act(async () => {
    trigger.click()
  })

  root.unmount()
  container.remove()
  return searchCalls.at(-1)
}

describe('RelationalPicker', () => {
  it('passes onCreateNew when create path exists and no_create is false', async () => {
    const searchProps = await openPicker({ relatedModel: 'project.status' })

    expect(searchProps?.onCreateNew).toBeTypeOf('function')
  })

  it('omits onCreateNew when no_create is true', async () => {
    const searchProps = await openPicker({ relatedModel: 'project.status', noCreate: true })

    expect(searchProps?.onCreateNew).toBeUndefined()
  })

  it('omits onCreateNew when related model has no create path', async () => {
    const searchProps = await openPicker({ relatedModel: 'unknown.model' })

    expect(searchProps?.onCreateNew).toBeUndefined()
  })
})
