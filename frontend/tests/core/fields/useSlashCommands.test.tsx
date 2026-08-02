// @vitest-environment jsdom

import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ContentType, SlashCommandConfig } from '@/core/fields/richText/slashCommandTypes'
import {
  clearSlashCommandsCache,
  useSlashCommands,
} from '@/core/fields/richText/useSlashCommands'

const dedupedFetchJsonMock = vi.fn()

vi.mock('@/core/api', () => ({
  dedupedFetchJson: (...args: unknown[]) => dedupedFetchJsonMock(...args),
}))

const API_CONFIGS: SlashCommandConfig[] = [
  {
    title: 'Heading 1',
    description: 'Large section heading',
    keywords: 'h1, heading',
    action_key: 'heading_1',
  },
  {
    title: 'Toggle',
    description: 'Collapsible content block',
    keywords: 'collapse, details',
    action_key: 'workspace_toggle',
  },
  {
    title: 'Page link',
    description: 'Insert a wikilink to another page',
    keywords: 'wikilink, internal, page',
    action_key: 'wikilink',
  },
]

interface HarnessSnapshot {
  loading: boolean
  error: string | null
  actionKeys: string[]
}

function SlashCommandsHarness({ contentType }: { contentType: ContentType }) {
  const { commands, loading, error } = useSlashCommands(contentType)
  return createElement('div', {
    'data-loading': String(loading),
    'data-error': error ?? '',
    'data-keys': commands.map((item) => item.actionKey).join(','),
  })
}

async function renderHarness(contentType: ContentType): Promise<HarnessSnapshot> {
  document.body.innerHTML = ''
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  await act(async () => {
    root.render(createElement(SlashCommandsHarness, { contentType }))
  })

  await act(async () => {
    await Promise.resolve()
  })

  const element = container.firstElementChild as HTMLElement
  return {
    loading: element.dataset.loading === 'true',
    error: element.dataset.error || null,
    actionKeys: element.dataset.keys ? element.dataset.keys.split(',').filter(Boolean) : [],
  }
}

describe('useSlashCommands', () => {
  beforeEach(() => {
    dedupedFetchJsonMock.mockReset()
    clearSlashCommandsCache()
    dedupedFetchJsonMock.mockResolvedValue(API_CONFIGS)
  })

  afterEach(() => {
    clearSlashCommandsCache()
  })

  it('fetches commands for the requested content type and builds html executors', async () => {
    const snapshot = await renderHarness('html')

    expect(dedupedFetchJsonMock).toHaveBeenCalledWith(
      '/api/document/slash/commands/?target_content_type=html',
    )
    expect(snapshot.loading).toBe(false)
    expect(snapshot.error).toBeNull()
    expect(snapshot.actionKeys).toEqual(['heading_1', 'workspace_toggle', 'wikilink'])
  })

  it('builds markdown executors and skips html-only commands', async () => {
    const snapshot = await renderHarness('markdown')

    expect(dedupedFetchJsonMock).toHaveBeenCalledWith(
      '/api/document/slash/commands/?target_content_type=markdown',
    )
    expect(snapshot.actionKeys).toEqual(['heading_1', 'wikilink'])
    expect(snapshot.actionKeys).not.toContain('workspace_toggle')
  })

  it('deduplicates API requests per content type', async () => {
    await renderHarness('html')
    await renderHarness('html')

    expect(dedupedFetchJsonMock).toHaveBeenCalledTimes(1)
  })

  it('surfaces fetch errors and returns an empty command list', async () => {
    dedupedFetchJsonMock.mockRejectedValueOnce(new Error('Network failure'))

    const snapshot = await renderHarness('text')

    expect(snapshot.loading).toBe(false)
    expect(snapshot.error).toBe('Network failure')
    expect(snapshot.actionKeys).toEqual([])
  })
})
