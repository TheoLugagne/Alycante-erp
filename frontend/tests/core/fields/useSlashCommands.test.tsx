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

const DOCUMENT_CONFIGS: SlashCommandConfig[] = [
  {
    title: 'Heading 1',
    description: 'Large section heading',
    keywords: 'h1, heading',
    action_type: 'insert_text',
    content_html: '<h1></h1>',
    content_markdown: '# ',
    content_text: '# ',
    action_key: 'heading_1',
    editor_scope: 'document',
  },
]

const WORKSPACE_CONFIGS: SlashCommandConfig[] = [
  ...DOCUMENT_CONFIGS,
  {
    title: 'Toggle',
    description: 'Collapsible content block',
    keywords: 'collapse, details',
    action_type: 'insert_text',
    content_html: '<details><summary>Toggle</summary></details>',
    action_key: 'workspace_toggle',
    editor_scope: 'workspace',
  },
  {
    title: 'Page link',
    description: 'Insert a wikilink to another page',
    keywords: 'wikilink, internal, page',
    action_type: 'insert_text',
    content_html: '<a href="#" data-wikilink="Page name">Page name</a>',
    content_markdown: '[[Page name]]',
    content_text: '[[Page name]]',
    action_key: 'wikilink',
    editor_scope: 'workspace',
  },
]

interface HarnessSnapshot {
  loading: boolean
  error: string | null
  actionKeys: string[]
}

function SlashCommandsHarness({
  contentType,
  editorScope = 'document',
}: {
  contentType: ContentType
  editorScope?: 'document' | 'workspace'
}) {
  const { commands, loading, error } = useSlashCommands(contentType, editorScope)
  return createElement('div', {
    'data-loading': String(loading),
    'data-error': error ?? '',
    'data-keys': commands.map((item) => item.actionKey).join(','),
  })
}

async function renderHarness(
  contentType: ContentType,
  editorScope: 'document' | 'workspace' = 'document',
): Promise<HarnessSnapshot> {
  document.body.innerHTML = ''
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  await act(async () => {
    root.render(createElement(SlashCommandsHarness, { contentType, editorScope }))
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
    dedupedFetchJsonMock.mockImplementation((url: string) => {
      if (url.includes('editor_scope=workspace')) {
        return Promise.resolve(WORKSPACE_CONFIGS)
      }
      return Promise.resolve(DOCUMENT_CONFIGS)
    })
  })

  afterEach(() => {
    clearSlashCommandsCache()
  })

  it('fetches document-scoped commands for the classic editor', async () => {
    const snapshot = await renderHarness('html')

    expect(dedupedFetchJsonMock).toHaveBeenCalledWith(
      '/api/document/slash/commands/?target_content_type=html&editor_scope=document',
    )
    expect(snapshot.loading).toBe(false)
    expect(snapshot.error).toBeNull()
    expect(snapshot.actionKeys).toEqual(['heading_1'])
  })

  it('fetches workspace-scoped commands including page links', async () => {
    const snapshot = await renderHarness('html', 'workspace')

    expect(dedupedFetchJsonMock).toHaveBeenCalledWith(
      '/api/document/slash/commands/?target_content_type=html&editor_scope=workspace',
    )
    expect(snapshot.actionKeys).toEqual(['heading_1', 'workspace_toggle', 'wikilink'])
  })

  it('builds markdown executors and skips html-only commands', async () => {
    const snapshot = await renderHarness('markdown', 'workspace')

    expect(dedupedFetchJsonMock).toHaveBeenCalledWith(
      '/api/document/slash/commands/?target_content_type=markdown&editor_scope=workspace',
    )
    expect(snapshot.actionKeys).toEqual(['heading_1', 'wikilink'])
    expect(snapshot.actionKeys).not.toContain('workspace_toggle')
  })

  it('deduplicates API requests per content type and editor scope', async () => {
    await renderHarness('html')
    await renderHarness('html')
    await renderHarness('html', 'workspace')
    await renderHarness('html', 'workspace')

    expect(dedupedFetchJsonMock).toHaveBeenCalledTimes(2)
  })

  it('surfaces fetch errors and returns an empty command list', async () => {
    dedupedFetchJsonMock.mockRejectedValueOnce(new Error('Network failure'))

    const snapshot = await renderHarness('text')

    expect(snapshot.loading).toBe(false)
    expect(snapshot.error).toBe('Network failure')
    expect(snapshot.actionKeys).toEqual([])
  })
})
