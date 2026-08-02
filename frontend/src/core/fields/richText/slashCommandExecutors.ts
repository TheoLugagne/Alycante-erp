import type { Editor, Range } from '@tiptap/core'
import { WORKSPACE_EMBEDDED_DATABASE_EVENT } from '../../workspace/workspaceEditorExtensions'
import { wikilinkHtml, wikilinkMarkdown } from '../../utils/wikilinks'
import { normalizeEditorLinkUrl } from './editorLinkUtils'
import type {
  ContentType,
  HtmlSlashCommandItem,
  SlashCommandConfig,
  SlashCommandExecutor,
  TextAreaSlashCommandItem,
} from './slashCommandTypes'

const TASK_LIST_HTML =
  '<ul data-type="taskList"><li data-type="taskItem" data-checked="false"><p>Task</p></li></ul>'

const TOGGLE_HTML =
  '<details class="workspace-toggle"><summary>Toggle</summary><p>Hidden content</p></details>'

const CALLOUT_HTML =
  '<div class="workspace-callout workspace-callout--info" data-callout="info"><p>Callout text</p></div>'

function htmlChain(editor: Editor, range: Range) {
  return editor.chain().focus().deleteRange(range)
}

function promptLinkInsertion(
  insert: (href: string, label: string) => void,
): void {
  const url = window.prompt('Link URL', 'https://')
  if (url === null || url.trim() === '') {
    return
  }
  const href = normalizeEditorLinkUrl(url)
  insert(href, url.trim())
}

export const slashCommandExecutors: Record<string, SlashCommandExecutor> = {
  heading_1: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).setHeading({ level: 1 }).run()
    },
    markdown: ({ insertText }) => {
      insertText('# ')
    },
    text: ({ insertText }) => {
      insertText('# ')
    },
  },
  heading_2: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).setHeading({ level: 2 }).run()
    },
    markdown: ({ insertText }) => {
      insertText('## ')
    },
    text: ({ insertText }) => {
      insertText('## ')
    },
  },
  heading_3: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).setHeading({ level: 3 }).run()
    },
    markdown: ({ insertText }) => {
      insertText('### ')
    },
    text: ({ insertText }) => {
      insertText('### ')
    },
  },
  bullet_list: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).toggleBulletList().run()
    },
    markdown: ({ insertText }) => {
      insertText('- ')
    },
    text: ({ insertText }) => {
      insertText('- ')
    },
  },
  ordered_list: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).toggleOrderedList().run()
    },
    markdown: ({ insertText }) => {
      insertText('1. ')
    },
    text: ({ insertText }) => {
      insertText('1. ')
    },
  },
  blockquote: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).toggleBlockquote().run()
    },
    markdown: ({ insertText }) => {
      insertText('> ')
    },
    text: ({ insertText }) => {
      insertText('> ')
    },
  },
  code_block: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).toggleCodeBlock().run()
    },
    markdown: ({ insertText }) => {
      insertText('```\n\n```')
    },
    text: ({ insertText }) => {
      insertText('```\n\n```')
    },
  },
  horizontal_rule: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).setHorizontalRule().run()
    },
    markdown: ({ insertText }) => {
      insertText('---\n')
    },
    text: ({ insertText }) => {
      insertText('---\n')
    },
  },
  link: {
    html: ({ editor, range }) => {
      promptLinkInsertion((href, label) => {
        htmlChain(editor, range)
          .insertContent(`<a href="${href}">${label}</a>`)
          .run()
      })
    },
    markdown: ({ insertText }) => {
      promptLinkInsertion((href, label) => {
        insertText(`[${label}](${href})`)
      })
    },
    text: ({ insertText }) => {
      promptLinkInsertion((href, label) => {
        insertText(`${label}: ${href}`)
      })
    },
  },
  workspace_task_list: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).insertContent(TASK_LIST_HTML).run()
    },
    markdown: ({ insertText }) => {
      insertText('- [ ] Task\n')
    },
    text: ({ insertText }) => {
      insertText('- [ ] Task\n')
    },
  },
  workspace_toggle: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).insertContent(TOGGLE_HTML).run()
    },
  },
  workspace_callout: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).insertContent(CALLOUT_HTML).run()
    },
    markdown: ({ insertText }) => {
      insertText('> [!info] Callout text\n')
    },
    text: ({ insertText }) => {
      insertText('[info] Callout text\n')
    },
  },
  wikilink: {
    html: ({ editor, range }) => {
      htmlChain(editor, range).insertContent(wikilinkHtml('Page name')).run()
    },
    markdown: ({ insertText }) => {
      insertText(wikilinkMarkdown('Page name'))
    },
    text: ({ insertText }) => {
      insertText(wikilinkMarkdown('Page name'))
    },
  },
  embedded_database: {
    html: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).run()
      window.dispatchEvent(
        new CustomEvent(WORKSPACE_EMBEDDED_DATABASE_EVENT, {
          detail: { editor },
        }),
      )
    },
  },
}

export function getSlashCommandExecutor(actionKey: string): SlashCommandExecutor | undefined {
  return slashCommandExecutors[actionKey]
}

export function parseSlashCommandKeywords(
  keywords: SlashCommandConfig['keywords'],
): string[] {
  if (!keywords) {
    return []
  }
  return keywords
    .split(',')
    .map((keyword) => keyword.trim())
    .filter(Boolean)
}

export function buildHtmlSlashCommandItems(
  configs: readonly SlashCommandConfig[],
): HtmlSlashCommandItem[] {
  return buildSlashCommandItemsForType(configs, 'html') as HtmlSlashCommandItem[]
}

export function buildTextAreaSlashCommandItems(
  configs: readonly SlashCommandConfig[],
  contentType: 'markdown' | 'text',
): TextAreaSlashCommandItem[] {
  return buildSlashCommandItemsForType(
    configs,
    contentType,
  ) as TextAreaSlashCommandItem[]
}

function buildSlashCommandItemsForType(
  configs: readonly SlashCommandConfig[],
  contentType: ContentType,
): Array<HtmlSlashCommandItem | TextAreaSlashCommandItem> {
  const items: Array<HtmlSlashCommandItem | TextAreaSlashCommandItem> = []

  for (const config of configs) {
    const executor = getSlashCommandExecutor(config.action_key)
    if (!executor) {
      continue
    }

    const run = executor[contentType]
    if (!run) {
      continue
    }

    items.push({
      actionKey: config.action_key,
      title: config.title,
      description: config.description,
      keywords: parseSlashCommandKeywords(config.keywords),
      command: run as HtmlSlashCommandItem['command'] & TextAreaSlashCommandItem['command'],
    })
  }

  return items
}

export function filterSlashCommandMenuItems<
  T extends HtmlSlashCommandItem | TextAreaSlashCommandItem,
>(items: readonly T[], query: string): T[] {
  const normalized = query.trim().toLowerCase()
  if (!normalized) {
    return [...items]
  }

  return items.filter((item) => {
    const haystack = [item.title, item.description, ...item.keywords].join(' ').toLowerCase()
    return haystack.includes(normalized)
  })
}
