import { describe, expect, it } from 'vitest'
import {
  buildHtmlSlashCommandItems,
  filterSlashCommandMenuItems,
} from '@/core/fields/richText/slashCommandExecutors'
import { createHtmlSlashCommandsExtension } from '@/core/fields/richText/htmlSlashCommands'
import type { SlashCommandConfig } from '@/core/fields/richText/slashCommandTypes'

const SAMPLE_CONFIGS: SlashCommandConfig[] = [
  {
    title: 'Heading 1',
    description: 'Large section heading',
    keywords: 'h1, heading',
    action_type: 'insert_text',
    content_html: '<h1></h1>',
    content_markdown: '# ',
    content_text: '# ',
    action_key: 'heading_1',
  },
  {
    title: 'Callout',
    description: 'Insert a callout block',
    keywords: 'info, note',
    action_type: 'insert_text',
    content_html: '<div class="workspace-callout"><p>Callout text</p></div>',
    content_markdown: '> [!info] Callout text\n',
    action_key: 'workspace_callout',
  },
]

describe('html slash commands extension', () => {
  it('builds a TipTap extension from fetched command configs', () => {
    const commands = buildHtmlSlashCommandItems(SAMPLE_CONFIGS)
    const extension = createHtmlSlashCommandsExtension(() => commands)

    expect(extension.name).toBe('htmlSlashCommands')
    expect(extension.config.addProseMirrorPlugins).toBeDefined()
  })

  it('filters commands through the extension getter at query time', () => {
    const commands = buildHtmlSlashCommandItems(SAMPLE_CONFIGS)
    const filtered = filterSlashCommandMenuItems(commands, 'callout')

    expect(filtered).toHaveLength(1)
    expect(filtered[0]?.actionKey).toBe('workspace_callout')
    expect(filtered.some((item) => item.actionKey === 'heading_1')).toBe(false)
  })

  it('returns all config-driven commands when the query is empty', () => {
    const commands = buildHtmlSlashCommandItems(SAMPLE_CONFIGS)
    const filtered = filterSlashCommandMenuItems(commands, '')

    expect(filtered).toHaveLength(2)
    expect(filtered.map((item) => item.actionKey)).toEqual(['heading_1', 'workspace_callout'])
  })

  it('matches commands by keyword metadata from the API config', () => {
    const commands = buildHtmlSlashCommandItems(SAMPLE_CONFIGS)
    const filtered = filterSlashCommandMenuItems(commands, 'h1')

    expect(filtered).toHaveLength(1)
    expect(filtered[0]?.actionKey).toBe('heading_1')
  })
})
