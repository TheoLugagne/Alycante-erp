// @vitest-environment jsdom

import { act, createElement, createRef } from 'react'
import { createRoot } from 'react-dom/client'
import { describe, expect, it, vi } from 'vitest'
import {
  SlashCommandList,
  type SlashCommandListRef,
} from '@/core/fields/richText/SlashCommandList'
import type { HtmlSlashCommandItem } from '@/core/fields/richText/slashCommandTypes'

function makeItems(count: number): HtmlSlashCommandItem[] {
  return Array.from({ length: count }, (_, index) => ({
    actionKey: `command_${index}`,
    title: `Command ${index}`,
    description: `Description ${index}`,
    command: vi.fn(),
  }))
}

async function renderList(items: HtmlSlashCommandItem[]) {
  document.body.innerHTML = ''
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)
  const listRef = createRef<SlashCommandListRef>()
  const command = vi.fn()

  await act(async () => {
    root.render(
      createElement(SlashCommandList, {
        ref: listRef,
        items,
        command,
      }),
    )
  })

  return { root, listRef, command, container }
}

describe('SlashCommandList', () => {
  it('scrolls the active item into view when selectedIndex changes', async () => {
    const scrollIntoView = vi.fn()
    HTMLElement.prototype.scrollIntoView = scrollIntoView

    const { listRef, container } = await renderList(makeItems(5))
    const buttons = container.querySelectorAll('button')
    expect(buttons).toHaveLength(5)

    scrollIntoView.mockClear()

    await act(async () => {
      listRef.current?.onKeyDown(
        new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }),
      )
    })

    expect(scrollIntoView).toHaveBeenCalledTimes(1)
    expect(scrollIntoView).toHaveBeenCalledWith({ block: 'nearest' })
  })
})
