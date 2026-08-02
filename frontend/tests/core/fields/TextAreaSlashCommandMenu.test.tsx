// @vitest-environment jsdom

import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { describe, expect, it, vi } from 'vitest'
import { TextAreaSlashCommandMenu } from '@/core/fields/richText/TextAreaSlashCommandMenu'
import type { TextAreaSlashCommandItem } from '@/core/fields/richText/slashCommandTypes'

const ITEMS: TextAreaSlashCommandItem[] = Array.from({ length: 5 }, (_, index) => ({
  actionKey: `command_${index}`,
  title: `Command ${index}`,
  description: `Description ${index}`,
  keywords: [],
  command: vi.fn(),
}))

async function renderMenu(selectedIndex: number) {
  document.body.innerHTML = ''
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)
  const onSelect = vi.fn()

  await act(async () => {
    root.render(
      createElement(TextAreaSlashCommandMenu, {
        items: ITEMS,
        selectedIndex,
        position: { top: 10, left: 20 },
        onSelect,
      }),
    )
  })

  return { root, onSelect, container }
}

describe('TextAreaSlashCommandMenu', () => {
  it('scrolls the active item into view when selectedIndex changes', async () => {
    const scrollIntoView = vi.fn()
    HTMLElement.prototype.scrollIntoView = scrollIntoView

    const { root } = await renderMenu(0)
    scrollIntoView.mockClear()

    await act(async () => {
      root.render(
        createElement(TextAreaSlashCommandMenu, {
          items: ITEMS,
          selectedIndex: 2,
          position: { top: 10, left: 20 },
          onSelect: vi.fn(),
        }),
      )
    })

    expect(scrollIntoView).toHaveBeenCalledTimes(1)
    expect(scrollIntoView).toHaveBeenCalledWith({ block: 'nearest' })
  })
})
