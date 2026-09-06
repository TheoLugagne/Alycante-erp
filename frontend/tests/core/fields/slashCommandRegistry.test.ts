import { describe, expect, it } from 'vitest'
import {
  buildHtmlSlashCommandItems,
  buildInsertTextExecutor,
  buildTextAreaSlashCommandItems,
  filterSlashCommandMenuItems,
  getSlashCommandExecutor,
  parseSlashCommandKeywords,
  registerSlashCommandExecutor,
  resolveSlashCommandActionType,
  resolveSlashCommandExecutor,
} from '@/core/fields/richText/slashCommandExecutors'
import type { SlashCommandConfig } from '@/core/fields/richText/slashCommandTypes'

const INSERT_TEXT_CONFIG: SlashCommandConfig = {
  title: 'Note',
  description: 'Insert a note prefix',
  keywords: 'note',
  action_type: 'insert_text',
  content_html: '<p>Note</p>',
  content_markdown: '> ',
  content_text: 'Note: ',
  action_key: 'custom_note',
}

const BUILTIN_CONFIG: SlashCommandConfig = {
  title: 'Custom builtin',
  description: 'Module action',
  action_type: 'builtin',
  action_key: 'test_builtin',
}

describe('slash command registry', () => {
  it('registers and resolves built-in executors', () => {
    registerSlashCommandExecutor('test_builtin', {
      markdown: ({ insertText }) => {
        insertText('builtin')
      },
    })

    expect(getSlashCommandExecutor('test_builtin')?.markdown).toBeDefined()
  })

  it('builds insert_text executors from API config without registry entries', () => {
    const executor = buildInsertTextExecutor(INSERT_TEXT_CONFIG)
    expect(executor?.html).toBeDefined()
    expect(executor?.markdown).toBeDefined()
    expect(executor?.text).toBeDefined()

    let inserted = ''
    executor?.markdown?.({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('> ')
  })

  it('resolves insert_text action type from content fields for legacy rows', () => {
    expect(
      resolveSlashCommandActionType({
        title: 'Legacy',
        description: 'Legacy row',
        content_markdown: '- ',
      }),
    ).toBe('insert_text')
  })

  it('merges insert_text configs and skips unknown builtins', () => {
    registerSlashCommandExecutor('test_builtin', {
      html: ({ editor, range }) => {
        editor.chain().focus().deleteRange(range).insertContent('<p>builtin</p>').run()
      },
      markdown: ({ insertText }) => {
        insertText('builtin')
      },
    })

    const configs: SlashCommandConfig[] = [
      INSERT_TEXT_CONFIG,
      BUILTIN_CONFIG,
      {
        title: 'Missing',
        description: 'Unknown builtin',
        action_type: 'builtin',
        action_key: 'missing_builtin',
      },
    ]

    const htmlItems = buildHtmlSlashCommandItems(configs)
    expect(htmlItems.map((item) => item.actionKey)).toEqual(['custom_note', 'test_builtin'])

    const markdownItems = buildTextAreaSlashCommandItems(configs, 'markdown')
    expect(markdownItems.map((item) => item.actionKey)).toEqual(['custom_note', 'test_builtin'])
  })

  it('parses comma-separated keywords', () => {
    expect(parseSlashCommandKeywords('h1, heading')).toEqual(['h1', 'heading'])
    expect(parseSlashCommandKeywords(null)).toEqual([])
    expect(parseSlashCommandKeywords('')).toEqual([])
  })

  it('filters menu items by title, description, and keywords', () => {
    const items = buildHtmlSlashCommandItems([INSERT_TEXT_CONFIG])
    expect(filterSlashCommandMenuItems(items, 'note')).toHaveLength(1)
    expect(filterSlashCommandMenuItems(items, 'missing')).toHaveLength(0)
  })

  it('returns all items when the filter query is empty or whitespace', () => {
    const items = buildHtmlSlashCommandItems([INSERT_TEXT_CONFIG])
    expect(filterSlashCommandMenuItems(items, '')).toEqual(items)
    expect(filterSlashCommandMenuItems(items, '   ')).toEqual(items)
  })

  it('skips rows with no executor for the requested content type', () => {
    const htmlOnly: SlashCommandConfig = {
      title: 'HTML only',
      description: 'Snippet',
      action_type: 'insert_text',
      content_html: '<p>Hi</p>',
    }
    const markdownItems = buildTextAreaSlashCommandItems([htmlOnly], 'markdown')
    expect(markdownItems).toHaveLength(0)
    expect(resolveSlashCommandExecutor(htmlOnly)).toBeDefined()
  })

  it('inserts text snippets for markdown editors from config', () => {
    const items = buildTextAreaSlashCommandItems([INSERT_TEXT_CONFIG], 'markdown')
    let inserted = ''
    items[0]?.command({ insertText: (text) => { inserted = text } })
    expect(inserted).toBe('> ')
  })
})
