import { describe, expect, it } from 'vitest'
import {
  buildHtmlSlashCommandItems,
  buildTextAreaSlashCommandItems,
  filterSlashCommandMenuItems,
  parseSlashCommandKeywords,
  slashCommandExecutors,
} from '@/core/fields/richText/slashCommandExecutors'
import type { SlashCommandConfig } from '@/core/fields/richText/slashCommandTypes'

const CORE_CONFIGS: SlashCommandConfig[] = [
  {
    sequence: 10,
    title: 'Heading 1',
    description: 'Large section heading',
    keywords: 'h1, heading',
    action_key: 'heading_1',
  },
  {
    sequence: 100,
    title: 'Toggle',
    description: 'Collapsible content block',
    keywords: 'collapse, details',
    action_key: 'workspace_toggle',
  },
  {
    sequence: 130,
    title: 'Page link',
    description: 'Insert a wikilink to another page',
    keywords: 'wikilink, internal, page',
    action_key: 'wikilink',
  },
]

describe('slash command registry', () => {
  it('defines executors for all seeded action keys', () => {
    const actionKeys = [
      'heading_1',
      'heading_2',
      'heading_3',
      'bullet_list',
      'ordered_list',
      'blockquote',
      'code_block',
      'horizontal_rule',
      'link',
      'workspace_task_list',
      'workspace_toggle',
      'workspace_callout',
      'wikilink',
      'embedded_database',
    ]

    for (const actionKey of actionKeys) {
      expect(slashCommandExecutors[actionKey]).toBeDefined()
    }
  })

  it('parses comma-separated keywords', () => {
    expect(parseSlashCommandKeywords('h1, heading')).toEqual(['h1', 'heading'])
    expect(parseSlashCommandKeywords(null)).toEqual([])
    expect(parseSlashCommandKeywords('')).toEqual([])
  })

  it('merges API configs with executors and skips unknown or unsupported types', () => {
    const configs: SlashCommandConfig[] = [
      ...CORE_CONFIGS,
      {
        title: 'Unknown',
        description: 'Missing executor',
        action_key: 'missing_action',
      },
    ]

    const htmlItems = buildHtmlSlashCommandItems(configs)
    expect(htmlItems.map((item) => item.actionKey)).toEqual([
      'heading_1',
      'workspace_toggle',
      'wikilink',
    ])

    const markdownItems = buildTextAreaSlashCommandItems(configs, 'markdown')
    expect(markdownItems.map((item) => item.actionKey)).toEqual(['heading_1', 'wikilink'])
    expect(markdownItems.some((item) => item.actionKey === 'workspace_toggle')).toBe(false)
  })

  it('filters menu items by title, description, and keywords', () => {
    const items = buildHtmlSlashCommandItems(CORE_CONFIGS)
    expect(filterSlashCommandMenuItems(items, 'wikilink')).toHaveLength(1)
    expect(filterSlashCommandMenuItems(items, 'collapse')).toHaveLength(1)
    expect(filterSlashCommandMenuItems(items, 'missing')).toHaveLength(0)
  })

  it('returns all items when the filter query is empty or whitespace', () => {
    const items = buildHtmlSlashCommandItems(CORE_CONFIGS)
    expect(filterSlashCommandMenuItems(items, '')).toEqual(items)
    expect(filterSlashCommandMenuItems(items, '   ')).toEqual(items)
  })

  it('preserves API config order when building menu items', () => {
    const items = buildHtmlSlashCommandItems(CORE_CONFIGS)
    expect(items.map((item) => item.actionKey)).toEqual([
      'heading_1',
      'workspace_toggle',
      'wikilink',
    ])
  })

  it('inserts markdown snippets via textarea executors', () => {
    const taskList = buildTextAreaSlashCommandItems(
      [
        {
          title: 'To-do list',
          description: 'Track tasks with checkboxes',
          action_key: 'workspace_task_list',
        },
      ],
      'markdown',
    )[0]

    let inserted = ''
    taskList?.command({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('- [ ] Task\n')

    const callout = buildTextAreaSlashCommandItems(
      [
        {
          title: 'Callout',
          description: 'Highlighted info block',
          action_key: 'workspace_callout',
        },
      ],
      'markdown',
    )[0]

    inserted = ''
    callout?.command({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('> [!info] Callout text\n')
  })

  it('inserts text snippets with plain formatting distinct from markdown', () => {
    const callout = buildTextAreaSlashCommandItems(
      [
        {
          title: 'Callout',
          description: 'Highlighted info block',
          action_key: 'workspace_callout',
        },
      ],
      'text',
    )[0]

    let inserted = ''
    callout?.command({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('[info] Callout text\n')

    const heading = buildTextAreaSlashCommandItems(
      [
        {
          title: 'Heading 2',
          description: 'Medium section heading',
          action_key: 'heading_2',
        },
      ],
      'text',
    )[0]

    inserted = ''
    heading?.command({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('## ')
  })

  it('inserts wikilink snippets for markdown and text editors', () => {
    const wikilink = buildTextAreaSlashCommandItems(
      [
        {
          title: 'Page link',
          description: 'Insert a wikilink to another page',
          action_key: 'wikilink',
        },
      ],
      'markdown',
    )[0]

    let inserted = ''
    wikilink?.command({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('[[Page name]]')

    const textWikilink = buildTextAreaSlashCommandItems(
      [
        {
          title: 'Page link',
          description: 'Insert a wikilink to another page',
          action_key: 'wikilink',
        },
      ],
      'text',
    )[0]

    inserted = ''
    textWikilink?.command({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('[[Page name]]')
  })
})
